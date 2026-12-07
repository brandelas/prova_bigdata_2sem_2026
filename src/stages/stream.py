import csv
import shutil
import tempfile
import uuid
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.types import StructType, StructField, StringType


def executar(
    entrada: Path,
    saida: Path,
    spark: SparkSession | None = None,
) -> None:
    criou_sessao = spark is None

    if spark is None:
        spark = (
            SparkSession.builder
            .appName("MercadoFacil-Streaming")
            .master("local[*]")
            .config("spark.sql.shuffle.partitions", "2")
            .getOrCreate()
        )

    schema = StructType([
        StructField("event_type", StringType(), True),
    ])

    nome_tabela = f"event_counts_{uuid.uuid4().hex}"

    try:
        with tempfile.TemporaryDirectory() as diretorio:
            pasta_entrada = Path(diretorio)

            shutil.copy2(
                entrada,
                pasta_entrada / "events.jsonl",
            )

            fluxo = (
                spark.readStream
                .schema(schema)
                .json(str(pasta_entrada))
            )

            contagem = (
                fluxo
                .groupBy("event_type")
                .count()
            )

            consulta = (
                contagem.writeStream
                .format("memory")
                .queryName(nome_tabela)
                .outputMode("complete")
                .trigger(availableNow=True)
                .start()
            )

            consulta.awaitTermination()

            resultado = (
                spark.sql(
                    f"SELECT event_type, count FROM {nome_tabela} "
                    "ORDER BY event_type ASC"
                )
                .collect()
            )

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

                escritor.writerow(["event_type", "count"])

                for linha in resultado:
                    escritor.writerow([
                        linha["event_type"],
                        linha["count"],
                    ])

    finally:
        if criou_sessao:
            spark.stop()