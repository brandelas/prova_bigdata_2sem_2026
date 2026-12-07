#!/bin/bash
set -e

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

if [ "$#" -lt 1 ]; then
    echo "Erro: informe o estagio." >&2
    exit 1
fi

STAGE="$1"
shift

exec python "$SCRIPT_DIR/src/main.py" "$STAGE" "$@"
