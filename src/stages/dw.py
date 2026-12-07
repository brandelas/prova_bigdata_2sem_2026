import csv
from pathlib import Path


def executar(entrada: Path, saida: Path) -> None:
    """Classifica as categorias pela receita usando um modelo dimensional."""

    with entrada.open("r", encoding="utf-8", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)

        if leitor.fieldnames != ["category", "revenue"]:
            raise ValueError("Cabeçalho inválido em revenue_by_category.csv")

        categorias = [
            {
                "category": linha["category"],
                "revenue": float(linha["revenue"]),
            }
            for linha in leitor
        ]

    categorias.sort(
        key=lambda item: (-item["revenue"], item["category"])
    )

    top_categorias = categorias[:5]

    saida.parent.mkdir(parents=True, exist_ok=True)

    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue", "rank"])

        for rank, categoria in enumerate(top_categorias, start=1):
            escritor.writerow([
                categoria["category"],
                f'{categoria["revenue"]:.2f}',
                rank,
            ])
