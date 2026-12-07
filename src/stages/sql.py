import csv
from pathlib import Path

from pyspark.sql import SparkSession


def executar(
    entrada: Path,
    saida: Path,
    spark: SparkSession | None = None,
) -> None:
    """Calcula a receita por categoria usando Spark SQL."""

    criou_sessao = spark is None

    if spark is None:
        spark = (
            SparkSession.builder
            .appName("MercadoFacil-SQL")
            .master("local[*]")
            .getOrCreate()
        )

    spark.sparkContext.setLogLevel("ERROR")

    try:
        eventos = spark.read.parquet(
            str(entrada / "events.parquet")
        )
        produtos = spark.read.parquet(
            str(entrada / "products.parquet")
        )

        eventos.createOrReplaceTempView("events")
        produtos.createOrReplaceTempView("products")

        resultado = spark.sql("""
            SELECT
                p.category,
                ROUND(SUM(e.price), 2) AS revenue
            FROM events e
            INNER JOIN products p
                ON e.product_id = p.product_id
            WHERE e.event_type = 'purchase'
            GROUP BY p.category
            ORDER BY p.category ASC
        """).collect()

        saida.parent.mkdir(parents=True, exist_ok=True)

        with saida.open(
            "w",
            encoding="utf-8",
            newline="",
        ) as arquivo:
            escritor = csv.writer(
                arquivo,
                lineterminator="\n",
            )
            escritor.writerow(["category", "revenue"])

            for linha in resultado:
                escritor.writerow([
                    linha["category"],
                    f'{linha["revenue"]:.2f}',
                ])

    finally:
        if criou_sessao:
            spark.stop()
