
import argparse
import sys
from pathlib import Path

from stages.wordcount import executar as executar_wordcount
from stages.stream import executar as executar_stream
from stages.nosql import executar as executar_nosql
from stages.rdd import executar as executar_rdd
from stages.sql import executar as executar_sql
from stages.ml import executar as executar_ml
from stages.nlp import executar as executar_nlp
from stages.dw import executar as executar_dw
from stages.viz import executar as executar_viz
from stages.pipeline import executar as executar_pipeline
from stages.api import executar as executar_api
from stages.api import executar as executar_api


STAGES = {
    "wordcount",
    "stream",
    "nosql",
    "rdd",
    "sql",
    "ml",
    "nlp",
    "dw",
    "viz",
    "pipeline",
    "api",
}

STAGE_HANDLERS = {
    "wordcount": executar_wordcount,
    "stream": executar_stream,
    "nosql": executar_nosql,
    "rdd": executar_rdd,
    "sql": executar_sql,
    "ml": executar_ml,
    "nlp": executar_nlp,
    "dw": executar_dw,
    "viz": executar_viz,
    "pipeline": executar_pipeline,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=sorted(STAGES))
    parser.add_argument("--input", required=True)
    parser.add_argument("--output")
    parser.add_argument("--port", type=int, default=8000)

    args = parser.parse_args()

    input_path = Path(args.input)

    if not input_path.exists():
        print(f"Erro: entrada inexistente: {args.input}", file=sys.stderr)
        return 1

    if args.stage == "api":
        if args.output is not None:
            print("Erro: o estÃ¡gio api nÃ£o aceita --output.", file=sys.stderr)
            return 1
        if not input_path.is_dir():
            print("Erro: a entrada da API deve ser um diretÃ³rio.", file=sys.stderr)
            return 1
        if not 1 <= args.port <= 65535:
            print("Erro: porta invÃ¡lida.", file=sys.stderr)
            return 1
    elif args.output is None:
        print("Erro: informe --output.", file=sys.stderr)
        return 1

    if args.stage == "api":
        try:
            executar_api(input_path, args.port)
            return 0
        except Exception as erro:
            print(f"Erro ao executar api: {erro}", file=sys.stderr)
            return 1
    if args.stage not in STAGE_HANDLERS:
        print(
            f"Erro: estÃ¡gio '{args.stage}' ainda nÃ£o implementado.",
            file=sys.stderr,
        )
        return 1

    try:
        STAGE_HANDLERS[args.stage](input_path, Path(args.output))
        return 0
    except Exception as erro:
        print(f"Erro ao executar {args.stage}: {erro}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())










