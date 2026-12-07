
import json
from collections import Counter
from pathlib import Path


CAMPOS = (
    "product_id",
    "category",
    "brand",
    "price",
    "title",
)


def parse_catalogo(conteudo: str) -> list[dict]:
    produtos = json.loads(conteudo)

    catalogo = []
    ids_encontrados = set()

    for produto in produtos:
        product_id = int(produto["product_id"])

        if product_id in ids_encontrados:
            raise ValueError(
                f"product_id duplicado: {product_id}"
            )

        ids_encontrados.add(product_id)

        documento = {
            "product_id": product_id,
            "category": str(produto["category"]),
            "brand": str(produto["brand"]),
            "price": float(produto["price"]),
            "title": str(produto["title"]),
        }

        catalogo.append(documento)

    return catalogo


def print_catalogo(catalogo: list[dict]) -> str:
    documentos = [
        {campo: produto[campo] for campo in CAMPOS}
        for produto in catalogo
    ]

    return json.dumps(
        documentos,
        ensure_ascii=False,
        indent=2,
    )


def executar(entrada: Path, saida: Path) -> None:
    conteudo = entrada.read_text(encoding="utf-8")

    produtos = parse_catalogo(conteudo)

    # Coleção documental indexada pelo identificador do produto.
    colecao_documentos = {
        produto["product_id"]: produto
        for produto in produtos
    }

    # Agregação por categoria, equivalente à operação $group.
    contagens = Counter(
        documento["category"]
        for documento in colecao_documentos.values()
    )

    resultado = dict(sorted(contagens.items()))

    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(
        json.dumps(
            resultado,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n",
        encoding="utf-8",
    )
