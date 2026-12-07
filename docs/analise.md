# Análise dos resultados

Os números deste documento foram calculados pelo próprio projeto:

- **amostra:** saída do estágio `pipeline` sobre `data/amostra` (seed 42);
- **volume intermediário (20.000 eventos):** gerado com
  `gerar_dados.py --modo escala --seed 42 --volume 20000` e processado pelo job
  ETL rodando localmente;
- **modelo e sentimento:** [`scripts/avaliar_analise.py`](../scripts/avaliar_analise.py),
  que repete a configuração exata do estágio `ml`, calcula linhas de base e
  cruza o sentimento do estágio `nlp` com o `rating`.

Para reproduzir:

```bash
python scripts/avaliar_analise.py --dados data/amostra aws-lab/data/pequeno
```

## 1. Resultados

### Amostra (60 eventos)

| Indicador | Valor |
|---|---|
| Eventos por tipo | 40 `view`, 14 `add_to_cart`, 6 `purchase` |
| Produtos por categoria | eletronicos 4, livros 3, moda 3 |
| Usuários com receita | 6 |
| Receita por categoria | livros 885,52 (48,76%) · eletronicos 679,58 (37,42%) · moda 251,16 (13,83%) |
| Categoria nº 1 | livros |
| Acurácia do modelo (`ml`) | 0,9444 |
| Sentimento das avaliações | 10 `neg`, 3 `neu`, 2 `pos` (15 avaliações) |

### Volume intermediário (20.000 eventos, job ETL local)

| Indicador | Valor |
|---|---|
| Eventos lidos / na silver / em quarentena | 20.000 / 20.000 / 0 |
| Produtos lidos / na silver / em quarentena | 1.000 / 1.000 / 0 |
| Funil (todas as categorias) | 12.114 `view` → 5.899 `add_to_cart` → 1.987 `purchase` |
| Receita por categoria | moda 107.189,71 · livros 99.081,99 · esporte 95.531,10 · eletronicos 92.897,71 · casa 91.298,55 |
| Acurácia do modelo | 0,8165 |
| Sentimento das avaliações | 1.654 `neg`, 1.632 `neu`, 1.714 `pos` (5.000 avaliações) |

### Em escala (5 milhões de eventos, AWS Glue)

Executado no AWS Academy Learner Lab em 07/12/2026 (evidências em
`aws-lab/evidencias/`).

| Indicador | Valor |
|---|---|
| Dados na raw | 657,3 MiB (`events.jsonl` 623,7 MiB + `products.json` 33,6 MiB) |
| Eventos lidos / na silver / em quarentena | 5.000.000 / 5.000.000 / 0 |
| Produtos lidos / na silver / em quarentena | 250.000 / 250.000 / 0 |
| Tempo do Glue Job (2 workers G.1X) | 179 s |
| Funil (todas as categorias) | 3.002.011 `view` → 1.497.651 `add_to_cart` → 500.338 `purchase` |

Receita por categoria (tabela gold `receita_por_categoria`, consultada no
Athena) e funil (gold `funil_por_categoria`):

| Categoria | Receita | Views | Carrinhos | Compras | View → compra |
|---|---:|---:|---:|---:|---:|
| casa | 25.766.547,13 | 602.670 | 300.855 | 100.951 | 16,75% |
| eletronicos | 25.745.953,17 | 602.853 | 300.839 | 100.496 | 16,67% |
| moda | 25.674.345,26 | 603.468 | 301.024 | 100.446 | 16,64% |
| livros | 25.315.759,77 | 598.291 | 298.446 | 99.347 | 16,61% |
| esporte | 25.076.682,32 | 594.729 | 296.487 | 99.098 | 16,66% |
| **Total** | **127.579.287,65** | | | **500.338** | |

### O que muda entre os volumes

Na amostra, `livros` concentra quase metade da receita, mas isso vem de apenas
6 compras. Com 20.000 eventos as cinco categorias ficam próximas (de 91 mil a
107 mil) e a ordem muda: `moda` passa a liderar e `livros` cai para o
segundo lugar. Em escala, a diferença entre a maior e a menor receita é de só 2,7% (casa
25,77 milhões; esporte 25,08 milhões), e `livros`, líder na amostra, fica em
4º lugar. As taxas de conversão convergem para cerca de 16,7% em todas as
categorias. É exatamente o que os pesos do gerador produzem: ele sorteia
`view`, `add_to_cart` e `purchase` com pesos 6, 3 e 1, então compras ÷
visualizações tende a 1/6 = 16,67%, sem relação com a categoria. A conclusão é que **a amostra serve para
validar a lógica, mas não para tirar conclusões de negócio**: qualquer ranking
com poucas compras é dominado pelo acaso, e mesmo em escala as diferenças
entre categorias refletem só o sorteio do gerador.

## 2. Avaliação crítica do modelo

### Linha de base escolhida: a classe majoritária

Só cerca de **10% dos eventos são compras** (`converteu = 1`). Com classes tão
desbalanceadas, um "modelo" que responde sempre "não converte" já acerta cerca
de 90%. Por isso a linha de base escolhida é a **classe majoritária**: um
modelo só tem valor se superar essa regra trivial. Como referência adicional,
calculei a acurácia esperada de um sorteio que respeita a proporção das
classes.

| | Amostra (18 no teste) | 20.000 eventos (6.000 no teste) |
|---|:---:|:---:|
| **Modelo do enunciado** (árvore de decisão) | **0,9444** | **0,8165** |
| Linha de base: sempre "não converte" | 0,8889 | 0,8995 |
| Sorteio estratificado (esperado) | 0,8148 | 0,8205 |
| Precisão / recall / F1 da classe "converte" | 1,00 / 0,50 / 0,67 | 0,11 / 0,12 / 0,12 |

**Na amostra o modelo parece bom, mas o resultado não se sustenta.** O
conjunto de teste tem 18 linhas e só 2 compras; o modelo acertou 1 delas. A
diferença para a linha de base (0,9444 contra 0,8889) é **uma única linha**.

**Com 20.000 eventos o modelo fica abaixo da linha de base** (0,8165 contra
0,8995): seria melhor não usar modelo nenhum. A precisão na classe "converte"
(11%) é praticamente a taxa de conversão geral (10%), ou seja, quando o modelo
diz "vai comprar", acerta tanto quanto um palpite aleatório. A acurácia dele é
quase igual à do sorteio estratificado (0,8165 contra 0,8205).

**Por quê:** no gerador, o tipo de cada evento é sorteado de forma
independente do preço e do usuário. `price`, `price_ratio` e `user_bucket` não
carregam informação sobre a compra. Mesmo assim, a árvore (sem limite de
profundidade) atribui importância a elas (`price` 0,50, `price_ratio` 0,35,
`user_bucket` 0,15): ela está **memorizando ruído** do treino, que não se
repete no teste. É um caso típico de sobreajuste.

**Conclusões:**

- Acurácia sozinha é enganosa com classes desbalanceadas; precisão, recall e F1
  da classe minoritária mostram que o modelo não detecta conversões.
- O valor 0,9444 exigido pelo contrato é reproduzível, mas não indica um bom
  modelo.

### Por que `event_type_idx` não pode ser feature

`event_type_idx` é a posição do `event_type` na lista
(`view` = 0, `add_to_cart` = 1, `purchase` = 2), e o rótulo é definido como
`converteu = 1` **se e somente se** o evento é `purchase`. Então
`event_type_idx = 2` é exatamente o mesmo que `converteu = 1`: a feature
**contém a resposta**. Isso é vazamento de rótulo (*target leakage*).

O teste confirma: com `event_type_idx`, a acurácia vai a **1,0** nos dois
volumes, e a árvore dá importância 1,0 a essa coluna e 0 às demais. O modelo
não aprende nada sobre o comportamento do cliente; ele só lê o rótulo
disfarçado. Na prática, o objetivo é prever **se** um evento vai virar compra
**antes** de saber o tipo final do evento; no momento da previsão, essa
informação não existe.

### O que eu melhoraria no modelo

1. Comparar sempre com a linha de base e reportar precisão, recall, F1 e
   PR-AUC da classe "converte", não só acurácia.
2. Usar validação cruzada estratificada em vez de uma única divisão, para
   medir a variação do resultado.
3. Limitar a árvore (`max_depth`, `min_samples_leaf`) ou usar
   `class_weight="balanced"` para reduzir o sobreajuste.
4. Principalmente, criar features com sinal de verdade, calculadas só com
   informação disponível antes da compra: histórico do usuário (compras
   anteriores, carrinhos abandonados), eventos anteriores na mesma sessão,
   desconto em relação ao preço de catálogo, categoria do produto.

## 3. Sentimento calculado × `rating`

| Sentimento (léxico) | Rating 1 | Rating 2 | Rating 3 | Rating 4 | Rating 5 | Rating médio |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| `neg` | 848 | 806 | | | | 1,49 |
| `neu` | | | 1.632 | | | 3,00 |
| `pos` | | | | 804 | 910 | 4,53 |

*(5.000 avaliações do volume intermediário; na amostra o padrão é o mesmo:
rating médio 1,5 para `neg`, 3,0 para `neu` e 4,0 para `pos`.)*

A relação é perfeita: **100% das avaliações** têm sentimento coerente com a
nota (`neg` só com 1 e 2, `neu` só com 3, `pos` só com 4 e 5).

Esse resultado **não prova que o método é bom**. O gerador usa apenas
**9 textos fixos** (3 de cada sentimento) e sorteia a nota a partir do mesmo
rótulo do texto. O léxico do enunciado contém exatamente as palavras desses
textos. A concordância de 100% é uma consequência da forma como os dados foram
gerados, e não seria esperada em avaliações reais.

## 4. Limitações da abordagem de sentimento

- **Negação:** "pessimo quebrou rapido **nao recomendo**" só sai `neg` porque
  tem três palavras negativas. A frase "nao recomendo" sozinha daria empate
  (`nao` negativo, `recomendo` positivo) e seria classificada como `neu`.
- **Variações de forma:** o léxico tem `rapida`, mas o texto negativo tem
  `rapido`; também não reconhece plurais, acentos ("não", "ótima") nem
  maiúsculas.
- **Contexto e intensidade:** "muito" e "bastante" contam como positivos
  sozinhos, mesmo em "muito ruim". Ironia e comparações não são tratadas.
- **Vocabulário fechado:** qualquer palavra fora das 23 do léxico é ignorada;
  avaliações neutras de verdade e avaliações com palavras desconhecidas caem
  no mesmo `neu`.
- **Separação por espaço:** pontuação fica grudada na palavra ("excelente!" não
  casa com "excelente").

### O que eu melhoraria

1. Normalizar o texto antes de contar: minúsculas, remoção de acentos e de
   pontuação, e redução das palavras ao radical (*stemming*).
2. Tratar negação: inverter a polaridade da palavra que vem logo depois de
   "nao" ou "nunca".
3. Usar um léxico de português maior e com pesos (por exemplo, OpLexicon ou
   SentiLex-PT).
4. Com avaliações reais, usar o próprio `rating` como rótulo para treinar um
   classificador supervisionado (TF-IDF com regressão logística, ou um modelo
   de linguagem em português) e medir o resultado com F1 num conjunto
   rotulado à parte.
