"""Job ETL da MercadoFacil: raw -> silver (+ quarentena) -> gold.

O mesmo script roda em dois lugares:

* AWS Glue (job ``glueetl``, Glue 4.0), lendo e gravando no S3;
* localmente, no container do projeto, lendo e gravando em disco.

Uso:

    python etl_mercadofacil.py --raw <dir_ou_s3_raw> --destino <dir_ou_s3_base>

``--raw`` precisa conter ``events.jsonl`` e ``products.json`` (os arquivos do
gerador, sem alteração), ou os caminhos podem ser dados por ``--events`` e
``--products``. Em ``--destino`` são criadas as pastas:

    silver/events/                 Parquet, particionado por event_type
    silver/products/               Parquet
    quarentena/events/             registros rejeitados + coluna motivo
    quarentena/products/           registros rejeitados + coluna motivo
    gold/receita_por_categoria/    tabela de negócio 1
    gold/funil_por_categoria/      tabela de negócio 2

As regras da silver estão documentadas em ``aws-lab/REGRAS_SILVER.md``.
"""

import argparse
import json
import sys

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

EVENT_TYPES = ("view", "add_to_cart", "purchase")

# Na leitura, todos os campos entram como texto. A tipagem é feita depois, de
# forma explícita, para que um valor de tipo errado vire um motivo de
# quarentena em vez de um nulo silencioso.
CORRUPT = "_corrupt_record"

SCHEMA_EVENTS_RAW = StructType(
    [
        StructField("event_id", StringType()),
        StructField("user_id", StringType()),
        StructField("product_id", StringType()),
        StructField("event_type", StringType()),
        StructField("price", StringType()),
        StructField("ts", StringType()),
        StructField(CORRUPT, StringType()),
    ]
)

SCHEMA_PRODUCTS_RAW = StructType(
    [
        StructField("product_id", StringType()),
        StructField("category", StringType()),
        StructField("brand", StringType()),
        StructField("price", StringType()),
        StructField("title", StringType()),
        StructField(CORRUPT, StringType()),
    ]
)


# --------------------------------------------------------------------- leitura


def _juntar(base: str, nome: str) -> str:
    return base.rstrip("/") + "/" + nome


def ler_events_raw(spark: SparkSession, caminho: str) -> DataFrame:
    """Lê events.jsonl (um JSON por linha) com todos os campos como texto.

    ``caminho`` pode ser o arquivo ou uma pasta só com arquivos de eventos.
    """
    df = (
        spark.read.schema(SCHEMA_EVENTS_RAW)
        .option("mode", "PERMISSIVE")
        .option("columnNameOfCorruptRecord", CORRUPT)
        .json(caminho)
    )
    # O Spark não permite consultar só a coluna de registro corrompido direto
    # do arquivo; o persist materializa a leitura e evita reler o arquivo.
    return df.persist()


def ler_products_raw(spark: SparkSession, caminho: str) -> DataFrame:
    """Lê products.json (um array JSON) com todos os campos como texto."""
    df = (
        spark.read.schema(SCHEMA_PRODUCTS_RAW)
        .option("multiLine", "true")
        .option("mode", "PERMISSIVE")
        .option("columnNameOfCorruptRecord", CORRUPT)
        .json(caminho)
    )
    return df.persist()


# -------------------------------------------------------------- regras comuns


def _vazio(coluna: str):
    return F.col(coluna).isNull() | (F.trim(F.col(coluna)) == "")


def _tipo_invalido(coluna: str, tipada: str):
    """Valor presente no raw que não converteu para o tipo esperado."""
    return F.col(coluna).isNotNull() & F.col(tipada).isNull()


def _preco_invalido(coluna: str):
    return (
        F.isnan(F.col(coluna))
        | (F.col(coluna) <= 0)
        | (F.col(coluna) == float("inf"))
    )


def _separar(df: DataFrame, motivo) -> tuple:
    """Divide o DataFrame em (válidos, rejeitados) a partir do motivo."""
    df = df.withColumn("motivo", motivo)
    validos = df.filter(F.col("motivo").isNull()).drop("motivo")
    rejeitados = df.filter(F.col("motivo").isNotNull())
    return validos, rejeitados


def _duplicatas(df: DataFrame, chave: str, ordem: list, motivo: str) -> tuple:
    """Mantém 1 registro por chave (o primeiro pela ordem dada)."""
    janela = Window.partitionBy(chave).orderBy(*ordem)
    df = df.withColumn("_n", F.row_number().over(janela))
    mantidos = df.filter(F.col("_n") == 1).drop("_n")
    duplicados = (
        df.filter(F.col("_n") > 1)
        .drop("_n")
        .withColumn("motivo", F.lit(motivo))
    )
    return mantidos, duplicados


# ------------------------------------------------------------------ products

COLUNAS_PRODUCTS_RAW = ["product_id", "category", "brand", "price", "title", CORRUPT]


def validar_products(raw: DataFrame) -> tuple:
    """Devolve (silver_products, quarentena_products)."""
    df = raw.withColumn("_product_id", F.col("product_id").cast("long")).withColumn(
        "_price", F.col("price").cast("double")
    )

    motivo = (
        F.when(F.col(CORRUPT).isNotNull(), F.lit("json_malformado"))
        .when(_vazio("product_id"), F.lit("campo_nulo:product_id"))
        .when(_vazio("category"), F.lit("campo_nulo:category"))
        .when(_vazio("price"), F.lit("campo_nulo:price"))
        .when(_tipo_invalido("product_id", "_product_id"), F.lit("tipo_invalido:product_id"))
        .when(_tipo_invalido("price", "_price"), F.lit("tipo_invalido:price"))
        .when(_preco_invalido("_price"), F.lit("preco_invalido"))
    )
    validos, rejeitados = _separar(df, motivo)

    validos, duplicados = _duplicatas(
        validos,
        "_product_id",
        [F.col("category"), F.col("_price"), F.col("title")],
        "duplicata_product_id",
    )

    silver = validos.select(
        F.col("_product_id").alias("product_id"),
        F.col("category"),
        F.col("brand"),
        F.col("_price").alias("price"),
        F.col("title"),
    )
    quarentena = rejeitados.unionByName(duplicados).select(*COLUNAS_PRODUCTS_RAW, "motivo")
    return silver, quarentena


# -------------------------------------------------------------------- events

COLUNAS_EVENTS_RAW = ["event_id", "user_id", "product_id", "event_type", "price", "ts", CORRUPT]


def validar_events(raw: DataFrame, products_silver: DataFrame) -> tuple:
    """Devolve (silver_events, quarentena_events)."""
    df = (
        raw.withColumn("_user_id", F.col("user_id").cast("long"))
        .withColumn("_product_id", F.col("product_id").cast("long"))
        .withColumn("_price", F.col("price").cast("double"))
        .withColumn("_ts", F.col("ts").cast("long"))
    )

    motivo = F.when(F.col(CORRUPT).isNotNull(), F.lit("json_malformado"))
    for campo in ("event_id", "user_id", "product_id", "event_type", "price", "ts"):
        motivo = motivo.when(_vazio(campo), F.lit(f"campo_nulo:{campo}"))
    for campo in ("user_id", "product_id", "price", "ts"):
        motivo = motivo.when(
            _tipo_invalido(campo, f"_{campo}"), F.lit(f"tipo_invalido:{campo}")
        )
    motivo = (
        motivo.when(~F.col("event_type").isin(*EVENT_TYPES), F.lit("event_type_fora_do_dominio"))
        .when(_preco_invalido("_price"), F.lit("preco_invalido"))
        .when(F.col("_ts") < 0, F.lit("ts_invalido"))
    )
    validos, rejeitados = _separar(df, motivo)

    validos, duplicados = _duplicatas(
        validos,
        "event_id",
        [F.col("_ts"), F.col("_user_id"), F.col("_product_id"), F.col("event_type"), F.col("_price")],
        "duplicata_event_id",
    )

    # Integridade referencial: o evento precisa apontar para um produto válido.
    ids_validos = products_silver.select(F.col("product_id").alias("_product_id")).distinct()
    sem_produto = validos.join(ids_validos, "_product_id", "left_anti").withColumn(
        "motivo", F.lit("produto_inexistente")
    )
    validos = validos.join(ids_validos, "_product_id", "left_semi")

    silver = validos.select(
        F.col("event_id"),
        F.col("_user_id").alias("user_id"),
        F.col("_product_id").alias("product_id"),
        F.col("event_type"),
        F.col("_price").alias("price"),
        F.col("_ts").alias("ts"),
        F.col("_ts").cast("timestamp").alias("event_time"),
    )
    quarentena = (
        rejeitados.unionByName(duplicados)
        .unionByName(sem_produto)
        .select(*COLUNAS_EVENTS_RAW, "motivo")
    )
    return silver, quarentena


# ---------------------------------------------------------------------- gold


def gold_receita_por_categoria(events: DataFrame, products: DataFrame) -> DataFrame:
    """Mesma regra do estágio sql: soma de events.price dos purchase por categoria."""
    return (
        events.filter(F.col("event_type") == "purchase")
        .join(products.select("product_id", "category"), "product_id")
        .groupBy("category")
        .agg(F.round(F.sum("price"), 2).cast("decimal(18,2)").alias("revenue"))
        .orderBy("category")
    )


def gold_funil_por_categoria(events: DataFrame, products: DataFrame) -> DataFrame:
    """Funil de conversão por categoria: views, carrinhos, compras e taxas."""
    contagem = lambda tipo, nome: F.sum(  # noqa: E731
        F.when(F.col("event_type") == tipo, 1).otherwise(0)
    ).cast("long").alias(nome)

    def taxa(numerador: str, denominador: str):
        return F.when(
            F.col(denominador) > 0,
            F.round(F.col(numerador) / F.col(denominador) * 100, 2),
        ).cast("decimal(7,2)")

    return (
        events.join(products.select("product_id", "category"), "product_id")
        .groupBy("category")
        .agg(
            contagem("view", "views"),
            contagem("add_to_cart", "carrinhos"),
            contagem("purchase", "compras"),
        )
        .withColumn("pct_view_para_carrinho", taxa("carrinhos", "views"))
        .withColumn("pct_view_para_compra", taxa("compras", "views"))
        .orderBy("category")
    )


# --------------------------------------------------------------------- gravação


def _contar_motivos(df: DataFrame) -> dict:
    return {linha["motivo"]: linha["count"] for linha in df.groupBy("motivo").count().collect()}


def executar(
    spark: SparkSession,
    raw: str,
    destino: str,
    events: str | None = None,
    products: str | None = None,
) -> dict:
    """Roda raw -> silver/quarentena -> gold e devolve um relatório de contagens.

    Por padrão lê ``<raw>/events.jsonl`` e ``<raw>/products.json``. Na AWS, cada
    base fica na sua pasta (``raw/events/``, ``raw/products/``), para que o
    Athena consiga criar uma tabela sobre cada uma; os caminhos vêm de
    ``--events`` e ``--products``.
    """
    products_raw = ler_products_raw(spark, products or _juntar(raw, "products.json"))
    events_raw = ler_events_raw(spark, events or _juntar(raw, "events.jsonl"))

    products_silver, products_quar = validar_products(products_raw)
    products_silver = products_silver.persist()

    events_silver, events_quar = validar_events(events_raw, products_silver)
    events_silver = events_silver.persist()

    # repartition pela mesma coluna da partição: cada event_type é gravado por
    # uma única tarefa, o que evita centenas de arquivos pequenos (ruins para
    # o Athena) e dezenas de writers Parquet abertos ao mesmo tempo.
    events_silver.repartition("event_type").write.mode("overwrite").partitionBy(
        "event_type"
    ).parquet(
        _juntar(destino, "silver/events")
    )
    products_silver.write.mode("overwrite").parquet(_juntar(destino, "silver/products"))
    events_quar.write.mode("overwrite").parquet(_juntar(destino, "quarentena/events"))
    products_quar.write.mode("overwrite").parquet(_juntar(destino, "quarentena/products"))

    # As tabelas gold são pequenas (uma linha por categoria): 1 arquivo cada.
    gold_receita_por_categoria(events_silver, products_silver).coalesce(1).write.mode(
        "overwrite"
    ).parquet(_juntar(destino, "gold/receita_por_categoria"))
    gold_funil_por_categoria(events_silver, products_silver).coalesce(1).write.mode(
        "overwrite"
    ).parquet(_juntar(destino, "gold/funil_por_categoria"))

    relatorio = {
        "events": {
            "lidos": events_raw.count(),
            "silver": events_silver.count(),
            "quarentena": _contar_motivos(events_quar),
        },
        "products": {
            "lidos": products_raw.count(),
            "silver": products_silver.count(),
            "quarentena": _contar_motivos(products_quar),
        },
    }
    return relatorio


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="ETL MercadoFacil (raw -> silver -> gold)")
    parser.add_argument("--raw", required=True, help="diretório/prefixo com os arquivos raw")
    parser.add_argument("--destino", required=True, help="diretório/prefixo base de saída")
    parser.add_argument("--events", help="caminho dos eventos (padrão: <raw>/events.jsonl)")
    parser.add_argument("--products", help="caminho dos produtos (padrão: <raw>/products.json)")
    # O Glue acrescenta argumentos próprios (--JOB_NAME, --job-bookmark-option...).
    args, _ = parser.parse_known_args(argv)

    spark = (
        SparkSession.builder.appName("MercadoFacil-ETL")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    relatorio = executar(spark, args.raw, args.destino, args.events, args.products)
    print(json.dumps(relatorio, ensure_ascii=False, sort_keys=True, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    # O Glue marca o job como FAILED em qualquer SystemExit, mesmo com codigo 0.
    codigo = main()
    if codigo:
        sys.exit(codigo)
