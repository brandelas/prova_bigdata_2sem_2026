
import json
import pytest

from hypothesis import given, strategies as st

from stages.nosql import parse_catalogo, print_catalogo

CAMPOS = [
    "product_id",
    "category",
    "brand",
    "price",
    "title",
]


@st.composite
def catalogos_validos(draw):
    ids = draw(
        st.lists(
            st.integers(min_value=1, max_value=100000),
            min_size=1,
            max_size=10,
            unique=True,
        )
    )

    produtos = []

    for product_id in ids:
        preco = draw(
            st.decimals(
                min_value="0.00",
                max_value="100000.00",
                places=2,
            )
        )

        produtos.append({
            "product_id": str(product_id),
            "category": draw(st.text(min_size=1, max_size=30)),
            "brand": draw(st.text(min_size=1, max_size=30)),
            "price": str(preco),
            "title": draw(st.text(min_size=1, max_size=50)),
        })

    return produtos


@given(produtos=catalogos_validos())
def test_round_trip_catalogo_com_hypothesis(produtos):
    original = json.dumps(produtos, ensure_ascii=False)

    catalogo = parse_catalogo(original)
    serializado = print_catalogo(catalogo)
    novamente = parse_catalogo(serializado)

    assert novamente == catalogo

    for produto in novamente:
        assert type(produto["product_id"]) is int
        assert type(produto["price"]) is float
        assert list(produto.keys()) == CAMPOS

import pytest


def test_rejeita_product_id_duplicado():
    original = """
    [
        {
            "product_id": "2000",
            "category": "eletronicos",
            "brand": "acme",
            "price": "373.36",
            "title": "produto um"
        },
        {
            "product_id": "2000",
            "category": "livros",
            "brand": "editora",
            "price": "50.00",
            "title": "produto dois"
        }
    ]
    """

    with pytest.raises(ValueError, match="product_id duplicado: 2000"):
        parse_catalogo(original)