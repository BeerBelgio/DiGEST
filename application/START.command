#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
DES="$HOME/Desktop/DES"
case "$(uname -m)" in
 x86_64) DEFAULT_PY="$DES/DiGEST-LAB-INTEL/.venv-3.15.2-svg-r2/bin/python" ;;
 arm64) DEFAULT_PY="$DES/DiGEST-LAB/.venv/bin/python" ;;
 *) echo 'BLOCKED: unsupported Mac architecture' >&2; exit 1 ;;
esac
PY="${DIGEST_PYTHON:-$DEFAULT_PY}"
case "$PY" in /*) ;; *) echo 'BLOCKED: use an absolute DIGEST_PYTHON path' >&2; exit 1;; esac
if [ ! -x "$PY" ]; then
 printf 'BLOCKED: qualified Python not available: %s\n' "$PY" >&2
 exit 1
fi
exec "$PY" -I -B "$ROOT/launch.py" "$@"
