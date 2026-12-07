# Modelo dimensional da MercadoFacil

O DDL completo e a consulta analítica estão em
[`modelo-dimensional.sql`](modelo-dimensional.sql) (dialeto PostgreSQL).

## Processo de negócio e grão

O processo modelado é a **interação do cliente com o catálogo**: visualizar um
produto, colocá-lo no carrinho e comprá-lo.

**Grão da tabela fato principal: um evento** (uma linha de `events.jsonl`,
identificada por `event_id`).

Por que o grão mais fino, e não um resumo diário por categoria:

- O mesmo fato responde à receita (soma dos eventos `purchase`) e ao funil
  (contagem de cada tipo de evento). Um fato só de compras não responderia ao
  funil; um fato já agregado não permitiria cortar por usuário ou por hora.
- Agregações (por dia, por categoria, por marca) podem sempre ser derivadas do
  grão atômico; o caminho inverso não é possível.
- O custo de guardar 5 milhões de linhas é baixo em armazenamento colunar
  (Parquet na silver), e o modelo continua o mesmo em escala.

Um segundo processo, as **avaliações** de produtos, vira uma segunda tabela
fato com grão próprio (uma avaliação). As duas compartilham a dimensão de
produto, o que forma uma **constelação de fatos** e permite cruzar receita e
satisfação por produto ou categoria.

## Diagrama (esquema estrela)

```
                         dim_data
                            │
 dim_usuario ─── fato_evento ─── dim_produto ─── fato_avaliacao
                            │
                     dim_tipo_evento
```

## Tabelas

### Fatos

| Tabela | Grão | Chaves | Medidas |
|---|---|---|---|
| `fato_evento` | 1 evento | `event_id` (dimensão degenerada, PK); FKs `data_sk`, `produto_sk`, `usuario_sk`, `tipo_evento_sk` | `qtd_evento` (sempre 1, **aditiva**); `receita` (= `preco` se `purchase`, senão 0, **aditiva**); `preco` (preço praticado no evento, **não aditiva**: usar média, nunca soma) |
| `fato_avaliacao` | 1 avaliação | `review_id` (PK); FK `produto_sk` | `rating` (1 a 5, **não aditiva**: média); `qtd_tokens` (**aditiva**); `sentimento` (`pos`, `neu`, `neg`, atributo para filtro e contagem) |

A medida `receita` é gravada já calculada (zero para eventos que não são
compra), em vez de calculada em cada consulta, por dois motivos: ela fica
**totalmente aditiva** em qualquer corte e fica impossível somar por engano o
preço de uma visualização.

### Dimensões

| Tabela | Chave substituta | Chave natural | Atributos | Por que |
|---|---|---|---|---|
| `dim_data` | `data_sk` (inteiro `AAAAMMDD`) | `data` | ano, trimestre, mês, nome do mês, dia, dia da semana, fim de semana | O `ts` é epoch; a dimensão permite agrupar por calendário sem funções de data em cada consulta. A hora do evento fica no fato (`hora`) para não multiplicar a dimensão por 24. |
| `dim_produto` | `produto_sk` | `product_id` | título, marca, categoria, preço de catálogo, `valido_de`, `valido_ate`, `atual` | **SCD tipo 2:** se um produto muda de categoria ou de preço, uma nova linha é criada e as vendas antigas continuam na categoria em que de fato aconteceram. |
| `dim_usuario` | `usuario_sk` | `user_id` | `user_bucket` (segmento usado no modelo de ML) | Separa o identificador pseudonimizado do fato; atributos sensíveis futuros (cidade, faixa etária) entram aqui, com controle de acesso próprio (LGPD). |
| `dim_tipo_evento` | `tipo_evento_sk` | `event_type` | `etapa_funil` (1 a 3), descrição | Domínio fechado de 3 valores; a ordem da etapa permite ordenar o funil corretamente nas consultas. |

**Chaves substitutas** (`_sk`) em todas as dimensões: desacoplam o DW dos
identificadores da origem e são necessárias para o SCD tipo 2 de produto (o
mesmo `product_id` pode ter várias linhas ao longo do tempo).

## Relação com o pipeline

| Pipeline | No modelo |
|---|---|
| silver `events` | carga de `fato_evento` (após a quarentena, então só eventos válidos) |
| silver `products` | carga de `dim_produto` |
| estágio `nlp` | `sentimento` e `qtd_tokens` de `fato_avaliacao` |
| estágio `sql` / gold `receita_por_categoria` | `SUM(receita)` agrupado por `dim_produto.categoria` |
| estágio `dw` (`top_categories.csv`) | a mesma agregação com `RANK()` sobre a receita |
| gold `funil_por_categoria` | contagem de `fato_evento` por `categoria` × `etapa_funil` |

## Consulta analítica

**Pergunta de negócio:** em cada mês, qual categoria mais fatura, quanto cada
uma converte de visualização em compra e qual é o ticket médio?

A consulta (no fim de `modelo-dimensional.sql`) agrega `fato_evento` por mês e
categoria, calcula receita, compras, taxa de conversão (compras ÷
visualizações) e ticket médio (receita ÷ compras), e usa `RANK()` para dar a
posição de cada categoria dentro do mês. Ela responde à pergunta do estágio
`dw` (ranking de categorias) com um corte temporal que o CSV não permite, e
mostra se uma categoria que fatura muito o faz por converter bem ou só por ter
ticket alto.
