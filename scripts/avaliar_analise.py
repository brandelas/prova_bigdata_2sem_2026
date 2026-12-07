"""Números usados em docs/analise.md.

Para a amostra e para um volume maior (gerado com gerar_dados.py), calcula:

* o modelo do estágio ml (mesma configuração do enunciado) e sua acurácia;
* linhas de base: classe majoritária e sorteio estratificado;
* precisão, recall, F1 e matriz de confusão da classe "converteu = 1";
* o mesmo modelo com event_type_idx, para mostrar o vazamento do rótulo;
* a relação entre o sentimento do estágio nlp e o rating das avaliações.

Uso (no container):
  python scripts/avaliar_analise.py --dados data/amostra aws-lab/data/pequeno
"""

import argparse
import csv
import json
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from stages.nlp import executar as executar_nlp  # noqa: E402

FEATURES = ["price", "price_ratio", "user_bucket"]


def _treinar(df: pd.DataFrame, colunas: list) -> dict:
    X_train, X_test, y_train, y_test = train_test_split(
        df[colunas], df["converteu"], test_size=0.3, random_state=42, shuffle=True
    )
    modelo = DecisionTreeClassifier(random_state=42).fit(X_train, y_train)
    previsto = modelo.predict(X_test)
    precisao, recall, f1, _ = precision_recall_fscore_support(
        y_test, previsto, average="binary", pos_label=1, zero_division=0
    )
    return {
        "linhas_teste": int(len(y_test)),
        "accuracy": round(accuracy_score(y_test, previsto), 4),
        "precisao_classe_1": round(float(precisao), 4),
        "recall_classe_1": round(float(recall), 4),
        "f1_classe_1": round(float(f1), 4),
        "matriz_confusao_[[vn,fp],[fn,vp]]": confusion_matrix(y_test, previsto, labels=[0, 1]).tolist(),
        "importancia_features": {
            c: round(float(v), 4) for c, v in zip(colunas, modelo.feature_importances_)
        },
        "_y_train": y_train,
        "_y_test": y_test,
    }


def avaliar_ml(caminho: Path) -> dict:
    df = pd.read_parquet(caminho)
    base = _treinar(df, FEATURES)
    y_train, y_test = base.pop("_y_train"), base.pop("_y_test")

    majoritaria = int(y_train.mode()[0])
    taxa_1_treino = float(y_train.mean())

    vazamento = _treinar(df, FEATURES + ["event_type_idx"])
    vazamento.pop("_y_train"), vazamento.pop("_y_test")

    return {
        "linhas": int(len(df)),
        "taxa_conversao_geral": round(float(df["converteu"].mean()), 4),
        "modelo_enunciado": base,
        "baseline_classe_majoritaria": {
            "classe_prevista": majoritaria,
            "accuracy": round(float((y_test == majoritaria).mean()), 4),
        },
        "baseline_sorteio_estratificado_accuracy_esperada": round(
            taxa_1_treino * float(y_test.mean()) + (1 - taxa_1_treino) * (1 - float(y_test.mean())), 4
        ),
        "com_event_type_idx_vazamento": {
            "accuracy": vazamento["accuracy"],
            "importancia_features": vazamento["importancia_features"],
        },
    }


def avaliar_sentimento(caminho_reviews: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp) / "sentiment.csv"
        executar_nlp(caminho_reviews, saida)
        with saida.open(encoding="utf-8", newline="") as arquivo:
            sentimento = {l["review_id"]: l["sentiment"] for l in csv.DictReader(arquivo)}

    tabela = defaultdict(Counter)
    textos = defaultdict(Counter)
    with caminho_reviews.open(encoding="utf-8") as arquivo:
        for linha in arquivo:
            r = json.loads(linha)
            s = sentimento[r["review_id"]]
            tabela[s][r["rating"]] += 1
            textos[s][r["text"]] += 1

    def rating_medio(contagem: Counter) -> float:
        total = sum(contagem.values())
        return round(sum(k * v for k, v in contagem.items()) / total, 2) if total else None

    coerentes = sum(
        n
        for s, contagem in tabela.items()
        for rating, n in contagem.items()
        if (s == "pos" and rating >= 4) or (s == "neg" and rating <= 2) or (s == "neu" and rating == 3)
    )
    total = sum(sum(c.values()) for c in tabela.values())
    return {
        "avaliacoes": total,
        "rating_por_sentimento": {s: dict(sorted(c.items())) for s, c in sorted(tabela.items())},
        "rating_medio_por_sentimento": {s: rating_medio(c) for s, c in sorted(tabela.items())},
        "pct_coerentes_com_rating": round(100 * coerentes / total, 2) if total else None,
        "textos_distintos": sum(len(c) for c in textos.values()),
        "textos_por_sentimento": {s: sorted(c) for s, c in sorted(textos.items())},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dados", nargs="+", default=["data/amostra"])
    args = parser.parse_args()

    resultado = {}
    for pasta in args.dados:
        pasta = Path(pasta)
        resultado[str(pasta)] = {
            "ml": avaliar_ml(pasta / "features.parquet"),
            "sentimento": avaliar_sentimento(pasta / "reviews.jsonl"),
        }
    print(json.dumps(resultado, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
