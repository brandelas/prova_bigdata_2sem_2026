import csv
from pathlib import Path


def executar(entrada: Path, saida: Path) -> None:
    """Calcula a participação percentual de cada categoria na receita."""

    with entrada.open("r", encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)

        if leitor.fieldnames != ["category", "revenue", "rank"]:
            raise ValueError("Cabeçalho inválido em top_categories.csv")

        categorias = [
            {
                "category": linha["category"],
                "revenue": float(linha["revenue"]),
                "rank": int(linha["rank"]),
            }
            for linha in leitor
        ]

    receita_total = sum(item["revenue"] for item in categorias)

    saida.parent.mkdir(parents=True, exist_ok=True)

    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue", "rank", "pct_share"])

        for categoria in sorted(categorias, key=lambda item: item["rank"]):
            percentual = (
                categoria["revenue"] / receita_total * 100
                if receita_total else 0.0
            )

            escritor.writerow([
                categoria["category"],
                f'{categoria["revenue"]:.2f}',
                categoria["rank"],
                f"{percentual:.2f}",
            ])
