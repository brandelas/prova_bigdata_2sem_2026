# Regras da camada silver

Este documento descreve as regras aplicadas pelo job
`aws-lab/job/etl_mercadofacil.py` ao transformar a camada **raw** na camada
**silver**, e o que acontece com os registros rejeitados.

## Camadas

| Camada | Onde fica | Conteúdo | Para que serve |
|---|---|---|---|
| raw | `raw/` | `events.jsonl` e `products.json` exatamente como o gerador produziu | Fonte imutável: permite reprocessar tudo do zero se uma regra mudar |
| silver | `silver/events/`, `silver/products/` | Parquet com tipos corretos e só registros válidos | Base confiável e barata de ler para qualquer análise |
| quarentena | `quarentena/events/`, `quarentena/products/` | Registros rejeitados, com o valor original e o motivo | Nenhum dado some sem rastro; permite investigar e corrigir a origem |
| gold | `gold/receita_por_categoria/`, `gold/funil_por_categoria/` | Tabelas de negócio agregadas | Consumo direto (Athena, painéis) |

## Como o job lê o raw

Todos os campos são lidos **como texto** (schema explícito com `StringType`)
e o modo `PERMISSIVE` guarda uma linha que não é JSON válido na coluna
`_corrupt_record`. A conversão para os tipos finais é feita depois, de forma
explícita. Isso separa dois problemas diferentes:

- o campo **não veio** (nulo ou vazio): motivo `campo_nulo:<campo>`;
- o campo **veio com valor que não é do tipo esperado** (por exemplo
  `user_id = "abc"`): motivo `tipo_invalido:<campo>`.

Se o schema já fosse numérico na leitura, o Spark transformaria `"abc"` em
nulo sem avisar, e o registro seria rejeitado pelo motivo errado (ou, pior,
aceito com um nulo).

## Regras de `events`

As regras são avaliadas **nesta ordem**, e o registro recebe o **primeiro**
motivo que se aplicar. Assim cada registro rejeitado tem exatamente um motivo.

| # | Regra | Motivo gravado | Justificativa |
|:---:|---|---|---|
| 1 | A linha precisa ser um JSON válido | `json_malformado` | Sem JSON válido não há como extrair nenhum campo. |
| 2 | `event_id`, `user_id`, `product_id`, `event_type`, `price` e `ts` não podem ser nulos nem vazios | `campo_nulo:<campo>` | Todos são usados nas agregações ou na deduplicação; um evento sem eles não é contável. |
| 3 | `user_id`, `product_id` e `ts` precisam converter para inteiro (`long`); `price` para `double` | `tipo_invalido:<campo>` | Garante os tipos da silver e evita somar texto. |
| 4 | `event_type` precisa estar em `{view, add_to_cart, purchase}` (exatamente, sem normalizar maiúsculas) | `event_type_fora_do_dominio` | O funil e a receita dependem desses três valores; outro valor distorceria as contagens. |
| 5 | `price` precisa ser maior que zero e finito (rejeita `0`, negativos, `NaN` e infinito) | `preco_invalido` | Um preço zero ou negativo indica erro de origem e afetaria a receita. |
| 6 | `ts` não pode ser negativo | `ts_invalido` | `ts` é epoch em segundos; valor negativo é data anterior a 1970. |
| 7 | `event_id` deve ser único: entre registros válidos com o mesmo `event_id`, fica o primeiro (por `ts`, depois pelos demais campos) | `duplicata_event_id` | Um evento reenviado não pode ser contado duas vezes na receita. |
| 8 | `product_id` precisa existir na silver de `products` | `produto_inexistente` | Sem produto não há categoria, e a receita por categoria perderia o evento sem explicação. |

Na silver, `events` ganha a coluna `event_time` (timestamp derivado de `ts`) e
é gravada **particionada por `event_type`**. As duas tabelas gold usam
principalmente as compras; com a partição, uma consulta que filtra
`event_type = 'purchase'` lê só cerca de 10% dos arquivos.

## Regras de `products`

| # | Regra | Motivo gravado |
|:---:|---|---|
| 1 | O arquivo precisa ser JSON válido | `json_malformado` |
| 2 | `product_id`, `category` e `price` não podem ser nulos nem vazios | `campo_nulo:<campo>` |
| 3 | `product_id` precisa converter para `long`; `price` para `double` | `tipo_invalido:<campo>` |
| 4 | `price` maior que zero e finito | `preco_invalido` |
| 5 | `product_id` único (fica o primeiro) | `duplicata_product_id` |

`brand` e `title` podem ser nulos: não são usados nas tabelas gold e rejeitar
um produto por isso descartaria a receita dele sem necessidade.

Os produtos são validados **antes** dos eventos, porque a regra 8 de `events`
depende da silver de `products`.

## Formato da quarentena

Cada registro rejeitado é gravado em Parquet com:

- os campos **originais, como texto**, exatamente como vieram no raw;
- `_corrupt_record`: a linha original, quando o JSON era inválido;
- `motivo`: o código da regra que rejeitou o registro.

Ao final, o job imprime um relatório em JSON com o número de registros lidos,
aceitos na silver e rejeitados por motivo, para `events` e `products`.

## Comportamento nos dados da prova

O `gerar_dados.py` produz dados **limpos**: nos dados gerados, a quarentena
sai vazia (por exemplo, na amostra: 60 eventos lidos, 60 na silver, 0 em
quarentena). As regras continuam necessárias, porque protegem o pipeline
contra dados reais. Para provar que cada regra funciona, o teste
`tests/test_job_etl.py` monta um raw com um registro inválido para cada regra
e confere o motivo de cada um na quarentena.

## Tabelas gold

| Tabela | Grão | Colunas | Pergunta de negócio |
|---|---|---|---|
| `receita_por_categoria` | 1 linha por categoria | `category`, `revenue` (decimal 18,2) | Quanto cada categoria fatura? Mesma regra do estágio `sql`: soma de `price` dos eventos `purchase`, unindo eventos e produtos por `product_id`. |
| `funil_por_categoria` | 1 linha por categoria | `category`, `views`, `carrinhos`, `compras`, `pct_view_para_carrinho`, `pct_view_para_compra` | Em que categoria o funil converte melhor ou pior? Taxas em %, com 2 casas; nulas quando não há `view`, para não dividir por zero. |

Na amostra, `receita_por_categoria` dá os mesmos valores do estágio `sql`
(eletronicos 679.58, livros 885.52, moda 251.16), o que confirma que a regra
da gold é a mesma da Parte A.
