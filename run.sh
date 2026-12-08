#!/usr/bin/env bash
set -euo pipefail
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
usage() {
echo "Uso: ./run.sh <estagio> --input <caminho> --output <arquivo>" >&2
echo " ./run.sh api" >&2
exit 1
}
[[ $# -ge 1 ]] || usage
STAGE="$1"
shift
INPUT=""
OUTPUT=""
while [[ $# -gt 0 ]]; do
case "$1" in
--input) INPUT="${2:-}"; shift 2 ;;
--output) OUTPUT="${2:-}"; shift 2 ;;
--port)   PORT="${2:-}";  shift 2 ;;

*) echo "Argumento desconhecido: $1" >&2; usage ;;
esac
done
if [[ "$STAGE" != "api" ]]; then
[[ -n "$INPUT" && -n "$OUTPUT" ]] || usage
fi
if [[ -n "${PYTHON:-}" ]]; then
PYTHON_BIN="$PYTHON"
elif [[ -x "$BASE_DIR/.venv/bin/python" ]]; then
PYTHON_BIN="$BASE_DIR/.venv/bin/python"
elif [[ -x "$BASE_DIR/venv/bin/python" ]]; then
PYTHON_BIN="$BASE_DIR/venv/bin/python"
elif PYTHON_BIN="$(command -v python3 || command -v python)"; then
:
else
echo "Python não encontrado" >&2
exit 3
fi
export PYSPARK_PYTHON="$PYTHON_BIN"
export PYSPARK_DRIVER_PYTHON="$PYTHON_BIN"
SCRIPT="$BASE_DIR/src/${STAGE}.py"
if [[ ! -f "$SCRIPT" ]]; then
echo "Estágio inválido ou script não encontrado: $SCRIPT" >&2
exit 2
fi
ARGS=()
if [[ -n "$INPUT" ]]; then
ARGS+=(--input "$INPUT")
fi
if [[ -n "$OUTPUT" ]]; then
mkdir -p "$(dirname "$OUTPUT")"
ARGS+=(--output "$OUTPUT")
fi
if [[ -n "${PORT:-}" ]]; then
  ARGS+=(--port "$PORT")
fi

cd "$BASE_DIR"
exec "$PYTHON_BIN" "$SCRIPT" "${ARGS[@]}"