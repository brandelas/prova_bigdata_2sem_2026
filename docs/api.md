# API HTTP — MercadoFacil

## Visão geral

A API disponibiliza os resultados produzidos pelos estágios anteriores. Ela usa
o servidor HTTP da biblioteca padrão do Python (`http.server`), sem
dependências externas, e funciona dentro do container sem rede e sem AWS.

O servidor carrega os arquivos uma única vez, na inicialização, e só faz
consultas: não escreve nada no disco.

## Como subir

1. Gere as saídas que a API lê, rodando o pipeline sobre a amostra. Ele grava
   `pipeline_summary.json` e copia `revenue_by_category.csv`,
   `top_categories.csv` e `dashboard_dataset.csv` para a mesma pasta:

   ```bash
   ./run.sh pipeline --input data/amostra --output output/pipeline_summary.json
   ```

2. Inicie o servidor apontando para essa pasta:

   ```bash
   ./run.sh api --input output --port 8000
   ```

   A porta padrão é `8000` (`--port` é opcional). O servidor escuta em
   `0.0.0.0`, imprime `API disponível na porta 8000.` quando está pronto e fica
   ativo até ser interrompido com `Ctrl+C`. O estágio `api` não aceita
   `--output`.

Pelo container, publicando a porta para o computador:

```bash
docker run --rm -p 8000:8000 -v "${PWD}:/app" -w /app prova-bigdata \
  bash run.sh api --input output
```

## Contrato

Todas as respostas são JSON em UTF-8 (`Content-Type: application/json;
charset=utf-8`), com chaves ordenadas e acentos sem escape. Valores monetários
e percentuais são **texto com 2 casas decimais**; `rank` é inteiro.

| Método e caminho | Status | Corpo |
|---|:---:|---|
| `GET /health` | 200 | `{"status": "ok"}` |
| `GET /receita-por-categoria` | 200 | lista de `{"category", "revenue"}`, ordenada por `category` |
| `GET /receita-por-categoria/{categoria}` | 200 | um objeto `{"category", "revenue"}` |
| `GET /receita-por-categoria/{categoria}` (inexistente) | 404 | `{"erro": "Categoria não encontrada."}` |
| `GET /top-categorias` | 200 | conteúdo de `dashboard_dataset.csv`: lista de `{"category", "pct_share", "rank", "revenue"}`, ordenada por `rank` |
| `GET /resumo` | 200 | conteúdo de `pipeline_summary.json` |
| qualquer outro caminho | 404 | `{"erro": "Rota não encontrada."}` |
| `POST`, `PUT`, `DELETE`, `PATCH`, `HEAD`, `OPTIONS` | 405 | `{"erro": "Método não permitido."}` (sem corpo no `HEAD`) |

Detalhes do caminho:

- a query string é ignorada (`/health?x=1` responde como `/health`);
- `{categoria}` aceita acentos e espaços codificados na URL
  (`/receita-por-categoria/eletr%C3%B4nicos`);
- a comparação diferencia maiúsculas (`/receita-por-categoria/Livros` é 404);
- categoria vazia ou com `/` (`/receita-por-categoria/livros/extra`) é 404.

## Exemplos

Respostas obtidas com a API servindo os resultados de `data/amostra`. No
PowerShell, use `curl.exe` (o `curl` do PowerShell é outro comando). A opção
`-i` mostra o status e os cabeçalhos (nos exemplos, `Server` e `Date` foram omitidos).

### Disponibilidade

```bash
curl -i http://localhost:8000/health
```

```
HTTP/1.0 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 16

{"status": "ok"}
```

### Receita por categoria

```bash
curl http://localhost:8000/receita-por-categoria
```

```json
[{"category": "eletronicos", "revenue": "679.58"}, {"category": "livros", "revenue": "885.52"}, {"category": "moda", "revenue": "251.16"}]
```

### Receita de uma categoria

```bash
curl http://localhost:8000/receita-por-categoria/livros
```

```json
{"category": "livros", "revenue": "885.52"}
```

### Categoria inexistente (404)

```bash
curl -i http://localhost:8000/receita-por-categoria/games
```

```
HTTP/1.0 404 Not Found
Content-Type: application/json; charset=utf-8

{"erro": "Categoria não encontrada."}
```

### Ranking com participação

```bash
curl http://localhost:8000/top-categorias
```

```json
[{"category": "livros", "pct_share": "48.76", "rank": 1, "revenue": "885.52"}, {"category": "eletronicos", "pct_share": "37.42", "rank": 2, "revenue": "679.58"}, {"category": "moda", "pct_share": "13.83", "rank": 3, "revenue": "251.16"}]
```

### Resumo do pipeline

```bash
curl http://localhost:8000/resumo
```

```json
{"categorias_ranqueadas": ["livros", "eletronicos", "moda"], "event_counts": {"add_to_cart": 14, "purchase": 6, "view": 40}, "ml_accuracy": 0.9444, "products_por_categoria": {"eletronicos": 4, "livros": 3, "moda": 3}, "sentiment_counts": {"neg": 10, "neu": 3, "pos": 2}, "top_category": "livros", "usuarios_com_receita": 6}
```

### Rota inexistente (404)

```bash
curl -i http://localhost:8000/vendas
```

```
HTTP/1.0 404 Not Found
Content-Type: application/json; charset=utf-8

{"erro": "Rota não encontrada."}
```

### Método não permitido (405)

```bash
curl -i -X POST http://localhost:8000/health
```

```
HTTP/1.0 405 Method Not Allowed
Content-Type: application/json; charset=utf-8

{"erro": "Método não permitido."}
```

## Implementação

O servidor é um `ThreadingHTTPServer`, da biblioteca padrão: cada requisição é
atendida numa thread própria, então clientes simultâneos não esperam uns pelos
outros. Os dados ficam em memória depois de carregados; como a API só lê, as
threads compartilham os dados sem precisar de travas.

Sem os métodos `do_HEAD` e `do_OPTIONS`, o `BaseHTTPRequestHandler` responderia
`501` com uma página HTML. Eles foram implementados para que todo método não
permitido responda `405` em JSON, como o contrato exige.

As escolhas e alternativas (Flask, FastAPI) estão em `DECISOES.md`.

## Testes

`tests/test_api.py` sobe o servidor real numa porta livre, com dados de teste,
e cobre todas as rotas, os casos de 404 (inclusive acentos, espaços e barra
codificada), os métodos com 405, a ordem das chaves, o `Content-Type` e o
`Content-Length`:

```bash
python -m pytest tests/test_api.py -q
```
