"""Testes do job ETL da nuvem (aws-lab/job/etl_mercadofacil.py), rodando local.

O gerador produz dados limpos, então a quarentena sai vazia no dataset real.
Por isso o primeiro teste monta um raw com um registro "sujo" para cada regra
da silver e confere que cada um cai na quarentena com o motivo certo.
"""

import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

RAIZ = Path(__file__).resolve().parents[1]
JOB = RAIZ / "aws-lab" / "job" / "etl_mercadofacil.py"

_spec = importlib.util.spec_from_file_location("etl_mercadofacil", JOB)
etl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(etl)


@pytest.fixture(scope="module")
def spark():
    sessao = (
        SparkSession.builder.master("local[2]")
        .appName("teste-job-etl")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
    yield sessao
    sessao.stop()


def _ler(spark, caminho):
    return [linha.asDict() for linha in spark.read.parquet(str(caminho)).collect()]


# ------------------------------------------------------- raw com dados sujos

PRODUCTS = [
    {"product_id": 1, "category": "livros", "brand": "a", "price": 10.0, "title": "t1"},
    {"product_id": 2, "category": "moda", "brand": "b", "price": 20.0, "title": "t2"},
    {"product_id": 2, "category": "moda", "brand": "b", "price": 20.0, "title": "t2"},
    {"product_id": 3, "category": None, "brand": "c", "price": 5.0, "title": "t3"},
    {"product_id": "x4", "category": "casa", "brand": "d", "price": 5.0, "title": "t4"},
    {"product_id": 5, "category": "casa", "brand": "d", "price": -1, "title": "t5"},
]


def _evento(event_id="e", user_id=1, product_id=1, event_type="view", price=10.0, ts=100):
    return json.dumps(
        {
            "event_id": event_id,
            "user_id": user_id,
            "product_id": product_id,
            "event_type": event_type,
            "price": price,
            "ts": ts,
        }
    )


EVENTS = [
    _evento("e1", product_id=1, event_type="purchase", price=10.5),  # válido
    _evento("e2", product_id=2, event_type="view", price=20.0),  # válido
    _evento("e3", product_id=2, event_type="purchase", price=19.99),  # válido
    _evento("e3", product_id=2, event_type="purchase", price=19.99),  # duplicata
    "{isto nao e json",  # json_malformado
    _evento(None),  # campo_nulo:event_id
    _evento("e6", user_id="abc"),  # tipo_invalido:user_id
    _evento("e7", event_type="refund"),  # fora do domínio
    _evento("e8", price=0),  # preco_invalido
    _evento("e9", price="NaN"),  # preco_invalido
    _evento("e10", product_id=99),  # produto_inexistente
    _evento("e11", product_id=3),  # produto_inexistente (produto em quarentena)
    _evento("e12", ts=-5),  # ts_invalido
]


@pytest.fixture(scope="module")
def resultado_sujo(spark, tmp_path_factory):
    raw = tmp_path_factory.mktemp("raw")
    (raw / "products.json").write_text(json.dumps(PRODUCTS), encoding="utf-8")
    (raw / "events.jsonl").write_text("\n".join(EVENTS) + "\n", encoding="utf-8")
    destino = tmp_path_factory.mktemp("lake")
    relatorio = etl.executar(spark, str(raw), str(destino))
    return relatorio, destino


def test_quarentena_de_products_tem_um_motivo_por_regra(resultado_sujo):
    relatorio, _ = resultado_sujo
    assert relatorio["products"] == {
        "lidos": 6,
        "silver": 2,
        "quarentena": {
            "campo_nulo:category": 1,
            "duplicata_product_id": 1,
            "preco_invalido": 1,
            "tipo_invalido:product_id": 1,
        },
    }


def test_quarentena_de_events_tem_um_motivo_por_regra(resultado_sujo):
    relatorio, _ = resultado_sujo
    assert relatorio["events"] == {
        "lidos": 13,
        "silver": 3,
        "quarentena": {
            "campo_nulo:event_id": 1,
            "duplicata_event_id": 1,
            "event_type_fora_do_dominio": 1,
            "json_malformado": 1,
            "preco_invalido": 2,
            "produto_inexistente": 2,
            "tipo_invalido:user_id": 1,
            "ts_invalido": 1,
        },
    }


def test_quarentena_guarda_o_registro_original(spark, resultado_sujo):
    _, destino = resultado_sujo
    linhas = _ler(spark, destino / "quarentena" / "events")
    tipo = next(l for l in linhas if l["motivo"] == "tipo_invalido:user_id")
    assert tipo["user_id"] == "abc"  # valor bruto preservado, como texto
    malformado = next(l for l in linhas if l["motivo"] == "json_malformado")
    assert malformado["_corrupt_record"] == "{isto nao e json"


def test_silver_events_tipada_e_particionada(spark, resultado_sujo):
    _, destino = resultado_sujo
    silver = spark.read.parquet(str(destino / "silver" / "events"))
    tipos = dict(silver.dtypes)
    assert tipos["user_id"] == "bigint"
    assert tipos["price"] == "double"
    assert tipos["event_time"] == "timestamp"
    assert sorted(r.event_id for r in silver.collect()) == ["e1", "e2", "e3"]
    particoes = sorted(p.name for p in (destino / "silver" / "events").iterdir() if p.is_dir())
    assert particoes == ["event_type=purchase", "event_type=view"]


def test_gold_com_dados_sujos(spark, resultado_sujo):
    _, destino = resultado_sujo
    receita = sorted(_ler(spark, destino / "gold" / "receita_por_categoria"), key=lambda l: l["category"])
    assert receita == [
        {"category": "livros", "revenue": Decimal("10.50")},
        {"category": "moda", "revenue": Decimal("19.99")},
    ]
    funil = {l["category"]: l for l in _ler(spark, destino / "gold" / "funil_por_categoria")}
    assert funil["moda"]["views"] == 1
    assert funil["moda"]["compras"] == 1
    assert funil["moda"]["pct_view_para_compra"] == Decimal("100.00")
    assert funil["livros"]["pct_view_para_compra"] is None  # sem views: sem divisão por zero


# ------------------------------------------- coerência com a Parte A (amostra)


def test_gold_na_amostra_bate_com_o_estagio_sql(spark, tmp_path):
    relatorio = etl.executar(spark, str(RAIZ / "data" / "amostra"), str(tmp_path))

    assert relatorio["events"] == {"lidos": 60, "silver": 60, "quarentena": {}}
    assert relatorio["products"] == {"lidos": 10, "silver": 10, "quarentena": {}}

    receita = {l["category"]: str(l["revenue"]) for l in _ler(spark, tmp_path / "gold" / "receita_por_categoria")}
    assert receita == {"eletronicos": "679.58", "livros": "885.52", "moda": "251.16"}

    funil = _ler(spark, tmp_path / "gold" / "funil_por_categoria")
    assert sum(l["views"] for l in funil) == 40
    assert sum(l["carrinhos"] for l in funil) == 14
    assert sum(l["compras"] for l in funil) == 6
