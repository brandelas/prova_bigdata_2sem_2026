import csv
import json
import shutil
import tempfile
from pathlib import Path

from pyspark.sql import SparkSession

from stages.wordcount import executar as executar_wordcount
from stages.stream import executar as executar_stream
from stages.nosql import executar as executar_nosql
from stages.rdd import executar as executar_rdd
from stages.sql import executar as executar_sql
from stages.ml import executar as executar_ml
from stages.nlp import executar as executar_nlp
from stages.dw import executar as executar_dw
from stages.viz import executar as executar_viz


def executar(entrada: Path, saida: Path) -> None:
    """Executa os estágios anteriores e gera o resumo integrado."""

    if not entrada.is_dir():
        raise ValueError("A entrada do pipeline deve ser um diretório.")

    spark = (
        SparkSession.builder
        .appName("MercadoFacil-Pipeline")
        .master("local[*]")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )

    spark.sparkContext.setLogLevel("ERROR")

    try:
        with tempfile.TemporaryDirectory() as diretorio:
            temporario = Path(diretorio)

            # 1. Contagem de palavras.
            executar_wordcount(
                entrada / "titles.txt",
                temporario / "wordcount.csv",
                spark,
            )

            # 2. Contagem de eventos em streaming.
            executar_stream(
                entrada / "events.jsonl",
                temporario / "event_counts.csv",
                spark,
            )

            # 3. Agregação do catálogo.
            executar_nosql(
                entrada / "products.json",
                temporario / "catalog_query.json",
            )

            # 4. Receita por usuário usando RDD.
            executar_rdd(
                entrada / "events.jsonl",
                temporario / "revenue_by_user.csv",
                spark,
            )

            # 5. Receita por categoria usando Spark SQL.
            executar_sql(
                entrada,
                temporario / "revenue_by_category.csv",
                spark,
            )

            # 6. Treinamento do modelo de classificação.
            executar_ml(
                entrada / "features.parquet",
                temporario / "ml_metrics.json",
            )

            # 7. Classificação de sentimentos.
            executar_nlp(
                entrada / "reviews.jsonl",
                temporario / "nlp_results.csv",
            )

            # 8. Ranking das categorias.
            executar_dw(
                temporario / "revenue_by_category.csv",
                temporario / "top_categories.csv",
                spark,
            )

            # 9. Preparação dos dados para visualização.
            executar_viz(
                temporario / "top_categories.csv",
                temporario / "dashboard_dataset.csv",
            )

            with (temporario / "event_counts.csv").open(
                encoding="utf-8",
                newline="",
            ) as arquivo:
                event_counts = {
                    linha["event_type"]: int(linha["count"])
                    for linha in csv.DictReader(arquivo)
                }

            products_por_categoria = json.loads(
                (temporario / "catalog_query.json").read_text(
                    encoding="utf-8"
                )
            )

            with (temporario / "revenue_by_user.csv").open(
                encoding="utf-8",
                newline="",
            ) as arquivo:
                usuarios_com_receita = sum(
                    1 for _ in csv.DictReader(arquivo)
                )

            with (temporario / "top_categories.csv").open(
                encoding="utf-8",
                newline="",
            ) as arquivo:
                categorias = sorted(
                    csv.DictReader(arquivo),
                    key=lambda linha: int(linha["rank"]),
                )

            ml_accuracy = json.loads(
                (temporario / "ml_metrics.json").read_text(
                    encoding="utf-8"
                )
            )["accuracy"]

            sentiment_counts = {
                "neg": 0,
                "neu": 0,
                "pos": 0,
            }

            with (temporario / "nlp_results.csv").open(
                encoding="utf-8",
                newline="",
            ) as arquivo:
                for linha in csv.DictReader(arquivo):
                    sentimento = linha["sentiment"]
                    sentiment_counts[sentimento] += 1

            # Preserva os arquivos necessários para a API.
            saida.parent.mkdir(parents=True, exist_ok=True)

            for nome in (
                "revenue_by_category.csv",
                "top_categories.csv",
                "dashboard_dataset.csv",
            ):
                shutil.copy2(temporario / nome, saida.parent / nome)

            resumo = {
                "event_counts": event_counts,
                "products_por_categoria": products_por_categoria,
                "usuarios_com_receita": usuarios_com_receita,
                "categorias_ranqueadas": [
                    linha["category"] for linha in categorias
                ],
                "top_category": (
                    categorias[0]["category"] if categorias else None
                ),
                "ml_accuracy": float(ml_accuracy),
                "sentiment_counts": sentiment_counts,
            }

            # sort_keys=True: as regras gerais exigem JSON com chaves
            # ordenadas (em todos os níveis), como já é feito na API.
            saida.write_text(
                json.dumps(
                    resumo,
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                ) + "\n",
                encoding="utf-8",
            )

    finally:
        spark.stop()
