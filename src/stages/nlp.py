import csv
import json
from pathlib import Path


PALAVRAS_POSITIVAS = {
    "excelente", "adorei", "recomendo", "otima", "rapida",
    "satisfeito", "perfeito", "funcionou", "bem", "gostei",
    "muito", "bastante", "super", "qualidade",
}

PALAVRAS_NEGATIVAS = {
    "pessimo", "quebrou", "nao", "ruim", "defeito",
    "horrivel", "decepcionado", "fraco", "perda",
}


def classificar_sentimento(texto: str) -> str:
    tokens = texto.split()

    positivas = sum(
        1 for token in tokens
        if token in PALAVRAS_POSITIVAS
    )

    negativas = sum(
        1 for token in tokens
        if token in PALAVRAS_NEGATIVAS
    )

    if positivas > negativas:
        return "pos"

    if negativas > positivas:
        return "neg"

    return "neu"


def executar(entrada: Path, saida: Path) -> None:
    """Conta tokens e classifica o sentimento das avaliações."""

    avaliacoes = []

    with entrada.open("r", encoding="utf-8") as arquivo:
        for linha in arquivo:
            avaliacao = json.loads(linha)
            texto = avaliacao["text"]
            tokens = len(texto.split())

            avaliacoes.append({
                "review_id": avaliacao["review_id"],
                "tokens": tokens,
                "sentiment": classificar_sentimento(texto),
            })

    avaliacoes.sort(key=lambda item: item["review_id"])

    saida.parent.mkdir(parents=True, exist_ok=True)

    with saida.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["review_id", "tokens", "sentiment"])

        for avaliacao in avaliacoes:
            escritor.writerow([
                avaliacao["review_id"],
                avaliacao["tokens"],
                avaliacao["sentiment"],
            ])
