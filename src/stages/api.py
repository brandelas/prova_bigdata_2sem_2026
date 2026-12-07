import csv
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit


def carregar_dados(entrada: Path) -> dict:
    """Carrega os resultados dos estágios anteriores."""

    with (entrada / "revenue_by_category.csv").open(
        "r", encoding="utf-8", newline=""
    ) as arquivo:
        leitor = csv.DictReader(arquivo)
        receitas = [
            {
                "category": linha["category"],
                "revenue": f'{float(linha["revenue"]):.2f}',
            }
            for linha in leitor
        ]

    receitas.sort(key=lambda item: item["category"])

    with (entrada / "dashboard_dataset.csv").open(
        "r", encoding="utf-8", newline=""
    ) as arquivo:
        leitor = csv.DictReader(arquivo)
        categorias = [
            {
                "category": linha["category"],
                "revenue": f'{float(linha["revenue"]):.2f}',
                "rank": int(linha["rank"]),
                "pct_share": f'{float(linha["pct_share"]):.2f}',
            }
            for linha in leitor
        ]

    categorias.sort(key=lambda item: item["rank"])

    with (entrada / "pipeline_summary.json").open(
        "r", encoding="utf-8"
    ) as arquivo:
        resumo = json.load(arquivo)

    return {
        "receitas": receitas,
        "categorias": categorias,
        "resumo": resumo,
    }


def criar_handler(dados: dict):
    class RequestHandler(BaseHTTPRequestHandler):

        def responder(self, status: int, conteudo: dict | list) -> None:
            corpo = json.dumps(
                conteudo,
                ensure_ascii=False,
                sort_keys=True,
            ).encode("utf-8")

            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()

            # Respostas a HEAD não podem ter corpo (RFC 9110).
            if self.command != "HEAD":
                self.wfile.write(corpo)

        def do_GET(self) -> None:
            caminho = urlsplit(self.path).path

            if caminho == "/health":
                self.responder(200, {"status": "ok"})

            elif caminho == "/receita-por-categoria":
                self.responder(200, dados["receitas"])

            elif caminho.startswith("/receita-por-categoria/"):
                categoria = unquote(
                    caminho[len("/receita-por-categoria/"):]
                )

                if not categoria or "/" in categoria:
                    self.responder(404, {"erro": "Categoria não encontrada."})
                    return

                resultado = next(
                    (
                        item for item in dados["receitas"]
                        if item["category"] == categoria
                    ),
                    None,
                )

                if resultado is None:
                    self.responder(404, {"erro": "Categoria não encontrada."})
                else:
                    self.responder(200, resultado)

            elif caminho == "/top-categorias":
                self.responder(200, dados["categorias"])

            elif caminho == "/resumo":
                self.responder(200, dados["resumo"])

            else:
                self.responder(404, {"erro": "Rota não encontrada."})

        def do_POST(self) -> None:
            self.responder(405, {"erro": "Método não permitido."})

        def do_PUT(self) -> None:
            self.responder(405, {"erro": "Método não permitido."})

        def do_DELETE(self) -> None:
            self.responder(405, {"erro": "Método não permitido."})

        def do_PATCH(self) -> None:
            self.responder(405, {"erro": "Método não permitido."})

        # Sem estes dois métodos, o BaseHTTPRequestHandler responde
        # 501 com uma página HTML em vez de 405 em JSON.
        def do_HEAD(self) -> None:
            self.responder(405, {"erro": "Método não permitido."})

        def do_OPTIONS(self) -> None:
            self.responder(405, {"erro": "Método não permitido."})

    return RequestHandler


def executar(entrada: Path, porta: int) -> None:
    """Inicia o servidor HTTP da API."""

    if not entrada.is_dir():
        raise ValueError("A entrada da API deve ser um diretório.")

    dados = carregar_dados(entrada)
    handler = criar_handler(dados)

    with ThreadingHTTPServer(("0.0.0.0", porta), handler) as servidor:
        print(f"API disponível na porta {porta}.", flush=True)
        servidor.serve_forever()