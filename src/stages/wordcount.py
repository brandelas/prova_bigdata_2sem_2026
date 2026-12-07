import csv
from pathlib import Path

from pyspark.sql import SparkSession


def executar(
    entrada: Path,
    saida: Path,
    spark: SparkSession | None = None,
) -> None:
    """Executa a contagem de palavras usando o paradigma MapReduce."""

    criou_sessao = spark is None

    if spark is None:
        spark = (
            SparkSession.builder
            .appName("MercadoFacil-WordCount")
            .master("local[*]")
            .getOrCreate()
        )

    sc = spark.sparkContext
    sc.setLogLevel("ERROR")

    try:
        # MAP: cada palavra gera um par (palavra, 1).
        palavras = sc.textFile(str(entrada)).flatMap(
            lambda linha: linha.split()
        )

        pares = palavras.map(lambda palavra: (palavra, 1))

        # SHUFFLE + REDUCE: agrupa palavras iguais e soma ocorrências.
        contagens = pares.reduceByKey(lambda a, b: a + b)

        # Ordenação: quantidade decrescente e palavra crescente.
        resultado = sorted(
            contagens.collect(),
            key=lambda item: (-item[1], item[0])
        )

        saida.parent.mkdir(parents=True, exist_ok=True)

        with saida.open("w", encoding="utf-8", newline="") as arquivo:
            escritor = csv.writer(arquivo, lineterminator="\n")
            escritor.writerow(["word", "count"])
            escritor.writerows(resultado)

    finally:
        if criou_sessao:
            spark.stop()