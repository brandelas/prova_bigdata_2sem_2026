# Visualização

Os dois gráficos abaixo foram gerados pelo script
[`scripts/gerar_graficos.py`](../scripts/gerar_graficos.py), a partir dos
resultados do próprio projeto:

- **Gráfico 1:** `dashboard_dataset.csv`, a saída do estágio `viz` (gravada pelo
  `pipeline` sobre `data/amostra`).
- **Gráfico 2:** a tabela gold `funil_por_categoria`, gerada pelo job ETL da
  nuvem rodando localmente sobre 20.000 eventos (`gerar_dados.py --modo escala
  --seed 42 --volume 20000`).

Para regerar as imagens (o `matplotlib` é instalado só nessa execução, para não
alterar o ambiente da correção):

```bash
docker run --rm -v "${PWD}:/app" -w /app prova-bigdata sh -c \
  "pip install -q matplotlib==3.8.4 && python scripts/gerar_graficos.py"
```

## Gráfico 1: quais categorias concentram a receita?

![Receita por categoria](img/receita_por_categoria.png)

**Pergunta de negócio:** em quais categorias a MercadoFacil deve concentrar
estoque e campanhas, considerando quanto cada uma fatura?

**Leitura:** na amostra, `livros` sozinha responde por quase metade da receita
(48,76%), enquanto `moda` fica abaixo de 14%.

**Por que este tipo de gráfico:** barras horizontais comparam magnitudes com
precisão, porque todas partem do zero e o olho compara comprimentos alinhados.
A orientação horizontal deixa os nomes das categorias legíveis sem girar o
texto. As barras seguem o `rank` do estágio `dw`, e o rótulo de cada uma traz o
valor e a participação (`pct_share`), então o gráfico mostra as duas colunas do
`dashboard_dataset.csv` sem precisar de um segundo eixo. Um gráfico de pizza
mostraria a participação, mas comparar ângulos é bem menos preciso que comparar
comprimentos.

**Cuidado na interpretação:** a amostra tem só 6 compras. Com 20.000 eventos, a
receita fica bem mais distribuída entre as 5 categorias (de cerca de R$ 91 mil
em `casa` a R$ 107 mil em `moda`). A concentração em `livros` é um efeito do
tamanho da amostra, e não deve orientar decisão de negócio sozinha.

## Gráfico 2: em que etapa do funil se perdem mais clientes?

![Funil por categoria](img/funil_por_categoria.png)

**Pergunta de negócio:** onde a MercadoFacil perde mais clientes, entre olhar o
produto e colocá-lo no carrinho, ou entre o carrinho e a compra? Alguma
categoria se comporta de forma diferente?

**Leitura:** a maior perda está entre o carrinho e a compra: só 32% a 36% dos
carrinhos viram compra (cerca de dois terços são abandonados), enquanto cerca
de metade das visualizações vira carrinho. `moda` é a categoria que melhor
converte carrinho em compra (36,4%) e `casa` a pior (31,6%).

**Por que este tipo de gráfico:** são duas taxas na mesma unidade (%), então
cabem num único eixo, e barras agrupadas permitem comparar as duas etapas
dentro de cada categoria e cada etapa entre as categorias. As categorias estão
em ordem alfabética para não sugerir um ranking que o gráfico não afirma. Um
gráfico de funil clássico mostraria bem as etapas, mas só de uma categoria por
vez; aqui o interesse é comparar as categorias.

**Cuidado na interpretação:** o gerador sorteia o tipo de cada evento de forma
independente, então as taxas são razões entre contagens de eventos, e não a
jornada real de cada usuário. Com dados reais, o funil deveria ser medido por
sessão ou por usuário. Além disso, as diferenças entre categorias são pequenas
(cerca de 5 pontos percentuais) e precisariam ser confirmadas no volume
completo antes de virar decisão.
