import csv
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.types import DoubleType, StringType, StructField, StructType

SCHEMA = StructType(
    [
        StructField("category", StringType()),
        StructField("revenue", DoubleType()),
    ]
)

# Consulta analítica típica de Data Warehouse: o ranking é calculado por uma
# função de janela sobre a tabela de receita por categoria. ROW_NUMBER (e não
# RANK) porque o contrato exige posições únicas e sequenciais: o empate de
# receita é desfeito pela categoria em ordem crescente.
CONSULTA_RANKING = """
    SELECT category, revenue, rank
    FROM (
        SELECT
            category,
            revenue,
            ROW_NUMBER() OVER (ORDER BY revenue DESC, category ASC) AS rank
        FROM receita_por_categoria
    ) AS ranqueadas
    WHERE rank <= 5
    ORDER BY rank
"""


def _validar_cabecalho(entrada: Path) -> None:
    with entrada.open("r", encoding="utf-8", newline="") as arquivo:
        cabecalho = next(csv.reader(arquivo), None)
    if cabecalho != ["category", "revenue"]:
        raise ValueError("Cabeçalho inválido em revenue_by_category.csv")


def executar(entrada: Path, saida: Path, spark: SparkSession | None = None) -> None:
    """Ranqueia as 5 categorias de maior receita com função de janela em Spark SQL."""

    _validar_cabecalho(entrada)

    if spark is None:
        # Reaproveita uma sessão já ativa (por exemplo, a do pipeline) sem
        # encerrá-la no fim; só cria e encerra a própria quando não há nenhuma.
        spark = SparkSession.getActiveSession()
    sessao_propria = spark is None
    if sessao_propria:
        spark = (
            SparkSession.builder.appName("MercadoFacil-DW")
            .master("local[*]")
            .config("spark.ui.showConsoleProgress", "false")
            .getOrCreate()
        )
        spark.sparkContext.setLogLevel("ERROR")

    try:
        (
            spark.read.schema(SCHEMA)
            .option("header", "true")
            .csv(str(entrada))
            .createOrReplaceTempView("receita_por_categoria")
        )
        linhas = spark.sql(CONSULTA_RANKING).collect()
    finally:
        if sessao_propria:
            spark.stop()

    saida.parent.mkdir(parents=True, exist_ok=True)

    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue", "rank"])

        for linha in linhas:
            escritor.writerow([linha["category"], f'{linha["revenue"]:.2f}', linha["rank"]])
