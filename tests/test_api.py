"""Testes da API HTTP (estagio api).

Sobe o servidor real numa porta livre (porta 0), com dados de teste
gravados em um diretorio temporario, e faz requisicoes HTTP de verdade.
"""

import csv
import http.client
import json
import threading
from http.server import ThreadingHTTPServer
from urllib.parse import quote

import pytest

from stages.api import carregar_dados, criar_handler, executar

RECEITAS = [
    {"category": "Livros", "revenue": "250.5"},
    {"category": "Eletrônicos", "revenue": "1500"},
    {"category": "Casa e Jardim", "revenue": "780.1"},
]

DASHBOARD = [
    {"category": "Livros", "revenue": "250.5", "rank": "3", "pct_share": "9.9"},
    {"category": "Eletrônicos", "revenue": "1500", "rank": "1", "pct_share": "59.29"},
    {"category": "Casa e Jardim", "revenue": "780.1", "rank": "2", "pct_share": "30.81"},
]

RESUMO = {"stages": ["rdd", "sql"], "status": "ok", "total_revenue": "2530.60"}

ROTAS_GET = [
    "/health",
    "/receita-por-categoria",
    "/receita-por-categoria/Livros",
    "/top-categorias",
    "/resumo",
    "/rota-inexistente",
]


# ---------------------------------------------------------------- fixtures


def _escrever_csv(caminho, linhas):
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=list(linhas[0]))
        escritor.writeheader()
        escritor.writerows(linhas)


@pytest.fixture
def entrada(tmp_path):
    _escrever_csv(tmp_path / "revenue_by_category.csv", RECEITAS)
    _escrever_csv(tmp_path / "dashboard_dataset.csv", DASHBOARD)
    (tmp_path / "pipeline_summary.json").write_text(
        json.dumps(RESUMO, ensure_ascii=False), encoding="utf-8"
    )
    return tmp_path


@pytest.fixture
def porta(entrada):
    handler = criar_handler(carregar_dados(entrada))
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    yield servidor.server_address[1]
    servidor.shutdown()
    servidor.server_close()


def requisitar(porta, metodo, caminho):
    """Faz uma requisicao e devolve (status, content_type, corpo_em_bytes)."""
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
    try:
        conexao.request(metodo, caminho)
        resposta = conexao.getresponse()
        corpo = resposta.read()
        return resposta.status, resposta.getheader("Content-Type"), corpo
    finally:
        conexao.close()


def get_json(porta, caminho):
    status, content_type, corpo = requisitar(porta, "GET", caminho)
    assert content_type == "application/json; charset=utf-8"
    return status, json.loads(corpo.decode("utf-8"))


# ------------------------------------------------------------ carregar_dados


def test_carregar_dados_formata_e_ordena(entrada):
    dados = carregar_dados(entrada)

    assert dados["receitas"] == [
        {"category": "Casa e Jardim", "revenue": "780.10"},
        {"category": "Eletrônicos", "revenue": "1500.00"},
        {"category": "Livros", "revenue": "250.50"},
    ]
    assert [c["rank"] for c in dados["categorias"]] == [1, 2, 3]
    assert dados["resumo"] == RESUMO


def test_executar_rejeita_entrada_que_nao_e_diretorio(entrada):
    with pytest.raises(ValueError):
        executar(entrada / "pipeline_summary.json", 0)


# ------------------------------------------------------------- rotas GET


def test_health(porta):
    assert get_json(porta, "/health") == (200, {"status": "ok"})


def test_health_ignora_query_string(porta):
    assert get_json(porta, "/health?verbose=1") == (200, {"status": "ok"})


def test_receita_por_categoria_lista_ordenada(porta):
    status, corpo = get_json(porta, "/receita-por-categoria")

    assert status == 200
    assert corpo == [
        {"category": "Casa e Jardim", "revenue": "780.10"},
        {"category": "Eletrônicos", "revenue": "1500.00"},
        {"category": "Livros", "revenue": "250.50"},
    ]


@pytest.mark.parametrize(
    ("categoria", "receita"),
    [
        ("Livros", "250.50"),
        ("Eletrônicos", "1500.00"),  # acento codificado na URL
        ("Casa e Jardim", "780.10"),  # espacos codificados na URL
    ],
)
def test_receita_de_uma_categoria(porta, categoria, receita):
    status, corpo = get_json(porta, "/receita-por-categoria/" + quote(categoria))

    assert status == 200
    assert corpo == {"category": categoria, "revenue": receita}


@pytest.mark.parametrize(
    "caminho",
    [
        "/receita-por-categoria/Inexistente",
        "/receita-por-categoria/",
        "/receita-por-categoria/Livros/extra",
        "/receita-por-categoria/Livros%2Fextra",  # barra codificada
        "/receita-por-categoria/livros",  # diferenca de maiuscula
    ],
)
def test_categoria_invalida_responde_404(porta, caminho):
    assert get_json(porta, caminho) == (404, {"erro": "Categoria não encontrada."})


def test_top_categorias_ordenadas_por_rank(porta):
    status, corpo = get_json(porta, "/top-categorias")

    assert status == 200
    assert corpo == [
        {"category": "Eletrônicos", "pct_share": "59.29", "rank": 1, "revenue": "1500.00"},
        {"category": "Casa e Jardim", "pct_share": "30.81", "rank": 2, "revenue": "780.10"},
        {"category": "Livros", "pct_share": "9.90", "rank": 3, "revenue": "250.50"},
    ]


def test_resumo(porta):
    assert get_json(porta, "/resumo") == (200, RESUMO)


@pytest.mark.parametrize("caminho", ["/rota-inexistente", "/", "/health/"])
def test_rota_inexistente_responde_404(porta, caminho):
    assert get_json(porta, caminho) == (404, {"erro": "Rota não encontrada."})


# ------------------------------------------------- formato das respostas


@pytest.mark.parametrize("caminho", ROTAS_GET)
def test_json_com_chaves_ordenadas_e_sem_escape(porta, caminho):
    _, _, corpo = requisitar(porta, "GET", caminho)
    texto = corpo.decode("utf-8")

    esperado = json.dumps(json.loads(texto), ensure_ascii=False, sort_keys=True)
    assert texto == esperado
    assert "\\u" not in texto  # acentos saem literais, nao como ô


@pytest.mark.parametrize("caminho", ROTAS_GET)
def test_content_length_confere(porta, caminho):
    conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
    try:
        conexao.request("GET", caminho)
        resposta = conexao.getresponse()
        corpo = resposta.read()
        assert int(resposta.getheader("Content-Length")) == len(corpo)
    finally:
        conexao.close()


# --------------------------------------------------------- outros metodos


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
def test_metodo_nao_permitido_responde_405_em_json(porta, metodo):
    status, content_type, corpo = requisitar(porta, metodo, "/health")

    assert status == 405
    assert content_type == "application/json; charset=utf-8"
    assert json.loads(corpo.decode("utf-8")) == {"erro": "Método não permitido."}


def test_head_responde_405_sem_corpo(porta):
    status, content_type, corpo = requisitar(porta, "HEAD", "/health")

    assert status == 405
    assert content_type == "application/json; charset=utf-8"
    assert corpo == b""