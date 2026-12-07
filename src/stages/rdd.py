
import csv
import json
from pathlib import Path

from pyspark.sql import SparkSession


def executar(
    entrada: Path,
    saida: Path,
    spark: SparkSession | None = None,
) -> None:
    """Calcula a receita total por usuário usando Spark RDD."""

    criou_sessao = spark is None

    if spark is None:
        spark = (
            SparkSession.builder
            .appName("MercadoFacil-RDD")
            .master("local[*]")
            .getOrCreate()
        )

    sc = spark.sparkContext
    sc.setLogLevel("ERROR")

    try:
        eventos = sc.textFile(str(entrada))

        compras = (
            eventos
            .map(lambda linha: json.loads(linha))
            .filter(lambda evento: evento["event_type"] == "purchase")
            .map(
                lambda evento: (
                    int(evento["user_id"]),
                    float(evento["price"]),
                )
            )
        )

        receita_por_usuario = (
            compras
            .reduceByKey(lambda valor_a, valor_b: valor_a + valor_b)
            .sortByKey(ascending=True)
            .collect()
        )

        saida.parent.mkdir(parents=True, exist_ok=True)

        with saida.open(
            "w",
            encoding="utf-8",
            newline="",
        ) as arquivo:
            escritor = csv.writer(arquivo, lineterminator="\n")
            escritor.writerow(["user_id", "revenue"])

            for user_id, receita in receita_por_usuario:
                escritor.writerow([user_id, f"{receita:.2f}"])

    finally:
        if criou_sessao:
            spark.stop()
