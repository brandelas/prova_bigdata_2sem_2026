# API HTTP — MercadoFacil

## Visão geral

A API disponibiliza os resultados produzidos pelos estágios anteriores. Utiliza o servidor HTTP da biblioteca padrão do Python, sem dependências externas adicionais.

O servidor carrega os arquivos na inicialização e disponibiliza consultas somente de leitura.


## Execução

Execute o pipeline antes de iniciar a API:

    ./run.sh pipeline --input data/amostra --output output/pipeline_summary.json


Inicie o servidor:

    ./run.sh api --input output --port 8000

A porta padrão é 8000. O servidor escuta em 0.0.0.0 e permanece ativo até ser interrompido com Ctrl+C.

## Endpoints

### GET /health

Verifica se a API está disponível. Retorna HTTP 200 e o JSON { status: ok }.

### GET /receita-por-categoria

Retorna a receita total por categoria, em ordem alfabética. Cada objeto contém category e revenue, com duas casas decimais.

### GET /receita-por-categoria/{categoria}

Retorna a receita de uma categoria específica. Exemplo: /receita-por-categoria/livros. Se não existir, retorna HTTP 404.


### GET /top-categorias

Retorna as categorias em ordem de ranking, com os campos category, revenue, rank e pct_share. Os valores monetários e percentuais possuem duas casas decimais.

### GET /resumo

Retorna o resumo consolidado do pipeline, com contagem de eventos, produtos por categoria, usuários com receita, categorias ranqueadas, categoria líder, acurácia do modelo e distribuição de sentimentos.


## Tratamento de erros

| Situação | Código HTTP |
|---|---:|
| Requisição válida | 200 |
| Rota inexistente | 404 |
| Categoria inexistente | 404 |
| Método não permitido | 405 |

As respostas de erro são retornadas em JSON, com a propriedade erro.

## Implementação

A API utiliza ThreadingHTTPServer, da biblioteca padrão http.server, permitindo atender clientes em threads distintas. Os dados são carregados na inicialização a partir dos arquivos revenue_by_category.csv, dashboard_dataset.csv e pipeline_summary.json. A API realiza consultas somente de leitura e não modifica os arquivos de entrada.

