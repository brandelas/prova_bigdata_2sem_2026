"""Gera os gráficos de docs/visualizacao.md a partir dos resultados do projeto.

Entradas:
  * dashboard_dataset.csv  (saída do estágio viz, gravada pelo pipeline)
  * gold/funil_por_categoria (saída do job ETL rodando localmente)

Uso (dentro do container, instalando o matplotlib só nesta execução, para não
alterar o ambiente da correção):

  docker run --rm -v "${PWD}:/app" -w /app prova-bigdata sh -c \
    "pip install -q matplotlib==3.8.4 && python scripts/gerar_graficos.py"
"""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TEXTO = "#191919"
TEXTO_2 = "#666666"
GRADE = "#e6e6e6"
SERIE_1 = "#257de0"
SERIE_2 = "#f47230"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "text.color": TEXTO,
        "axes.labelcolor": TEXTO_2,
        "xtick.color": TEXTO_2,
        "ytick.color": TEXTO,
        "axes.edgecolor": GRADE,
    }
)


def _eixo_limpo(ax):
    for lado in ("top", "right", "left"):
        ax.spines[lado].set_visible(False)
    ax.spines["bottom"].set_color(GRADE)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True, color=GRADE, linewidth=0.8)
    ax.set_axisbelow(True)


def _brl(valor: float) -> str:
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ----------------------------------------------------------------- leitura


def ler_dashboard(caminho: Path) -> list:
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    linhas.sort(key=lambda l: int(l["rank"]))
    return [
        {"category": l["category"], "revenue": float(l["revenue"]), "pct_share": float(l["pct_share"])}
        for l in linhas
    ]


def ler_funil(caminho: Path) -> list:
    import pandas as pd

    df = pd.read_parquet(caminho).sort_values("category")
    return df[["category", "views", "carrinhos", "compras"]].to_dict("records")


# ---------------------------------------------------------------- gráficos


def grafico_receita(dados: list, saida: Path) -> None:
    """Pergunta: quais categorias concentram a receita?"""
    categorias = [d["category"] for d in dados][::-1]
    receitas = [d["revenue"] for d in dados][::-1]
    pcts = [d["pct_share"] for d in dados][::-1]

    fig, ax = plt.subplots(figsize=(8, 0.75 * len(dados) + 1.9), dpi=150)
    barras = ax.barh(categorias, receitas, height=0.5, color=SERIE_1)
    _eixo_limpo(ax)
    ax.set_xlim(0, max(receitas) * 1.42)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: _brl(x)[:-3]))

    for barra, receita, pct in zip(barras, receitas, pcts):
        ax.text(
            barra.get_width() + max(receitas) * 0.02,
            barra.get_y() + barra.get_height() / 2,
            f"{_brl(receita)}  ·  " + f"{pct:.2f}%".replace(".", ","),
            va="center",
            color=TEXTO,
            fontsize=10,
        )

    fig.suptitle("Quais categorias concentram a receita?", x=0.02, ha="left", fontsize=14, weight="bold")
    ax.set_title(
        "Receita de compras por categoria e participação no total (amostra, estágio viz)",
        loc="left",
        color=TEXTO_2,
        fontsize=10,
        pad=10,
    )
    fig.text(0.02, 0.02, "Fonte: dashboard_dataset.csv (pipeline sobre data/amostra, seed 42)", color=TEXTO_2, fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(saida, facecolor="white")
    plt.close(fig)


def grafico_funil(dados: list, saida: Path) -> None:
    """Pergunta: em que etapa do funil a MercadoFacil perde mais clientes?"""
    categorias = [d["category"] for d in dados][::-1]
    view_carrinho = [d["carrinhos"] / d["views"] * 100 for d in dados][::-1]
    carrinho_compra = [d["compras"] / d["carrinhos"] * 100 for d in dados][::-1]

    fig, ax = plt.subplots(figsize=(8, 0.8 * len(dados) + 2.2), dpi=150)
    posicoes = range(len(categorias))
    altura = 0.34
    b1 = ax.barh([p + altura / 2 + 0.01 for p in posicoes], view_carrinho, height=altura, color=SERIE_1, label="view → carrinho")
    b2 = ax.barh([p - altura / 2 - 0.01 for p in posicoes], carrinho_compra, height=altura, color=SERIE_2, label="carrinho → compra")
    _eixo_limpo(ax)
    ax.set_yticks(list(posicoes), categorias)
    ax.set_xlim(0, 62)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{x:.0f}%"))

    for grupo in (b1, b2):
        for barra in grupo:
            ax.text(
                barra.get_width() + 0.8,
                barra.get_y() + barra.get_height() / 2,
                f"{barra.get_width():.1f}%".replace(".", ","),
                va="center",
                color=TEXTO,
                fontsize=9,
            )

    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=10)
    fig.suptitle("Em que etapa do funil se perdem mais clientes?", x=0.02, ha="left", fontsize=14, weight="bold")
    ax.set_title(
        "Taxa de passagem entre etapas, por categoria (% de quem chegou à etapa anterior)",
        loc="left",
        color=TEXTO_2,
        fontsize=10,
        pad=30,
    )
    total_v = sum(d["views"] for d in dados)
    fig.text(
        0.02,
        0.02,
        "Fonte: gold/funil_por_categoria (job ETL local sobre "
        + f"{total_v + sum(d['carrinhos'] + d['compras'] for d in dados):,}".replace(",", ".")
        + " eventos, seed 42)",
        color=TEXTO_2,
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.97))
    fig.savefig(saida, facecolor="white")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dashboard", default="output/dashboard_dataset.csv")
    parser.add_argument("--funil", default="output/lake/gold/funil_por_categoria")
    parser.add_argument("--saida", default="docs/img")
    args = parser.parse_args()

    saida = Path(args.saida)
    saida.mkdir(parents=True, exist_ok=True)

    dashboard = ler_dashboard(Path(args.dashboard))
    funil = ler_funil(Path(args.funil))

    grafico_receita(dashboard, saida / "receita_por_categoria.png")
    grafico_funil(funil, saida / "funil_por_categoria.png")

    for d in dashboard:
        print(f"receita  {d['category']:<12} {d['revenue']:>10.2f}  {d['pct_share']:.2f}%")
    for d in funil:
        print(
            f"funil    {d['category']:<12} views={d['views']} carrinhos={d['carrinhos']} compras={d['compras']} "
            f"v->c={d['carrinhos'] / d['views'] * 100:.1f}% c->c={d['compras'] / d['carrinhos'] * 100:.1f}%"
        )


if __name__ == "__main__":
    main()
