#!/usr/bin/env bash
# PDF-to-Markdown CLI wrapper that auto-discovers the project venv.
# Usage: ./pdf2md.sh convert input.pdf --device cpu
#        ./pdf2md.sh batch ./pdfs/ -o ./out/
#        ./pdf2md.sh config

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Try common venv locations
for VENV_NAME in venv .venv env; do
    VENV_DIR="${SCRIPT_DIR}/${VENV_NAME}"
    if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" || "$OSTYPE" == "win32" ]]; then
        VENV_PY="${VENV_DIR}/Scripts/python.exe"
        VENV_BIN="${VENV_DIR}/Scripts"
    else
        VENV_PY="${VENV_DIR}/bin/python"
        VENV_BIN="${VENV_DIR}/bin"
    fi

    if [[ -x "$VENV_PY" ]]; then
        break
    fi
done

if [[ ! -x "$VENV_PY" ]]; then
    echo "[ERROR] Virtual environment not found." >&2
    echo "Run: python3 -m venv venv && venv/bin/pip install -e ." >&2
    exit 1
fi

# Prepend venv bin to PATH so marker_single is discoverable
export PATH="${VENV_BIN}:${PATH}"

# Forward all arguments to pdf2md
exec "$VENV_PY" -m pdf2md.cli "$@"
