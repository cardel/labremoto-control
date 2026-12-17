#!/usr/bin/env bash
# Traduce los modelos de ../uppaal a TChecker, verifica los estados de error
# y guarda la salida en salida-tchecker.txt y las trazas en trazas/.
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
TCHECKER="${TCHECKER:-$HOME/herramientas/tchecker}"
TCK="$TCHECKER/build/src/tck-reach"
if [[ ! -x "$TCK" ]]; then
  echo "No encuentro $TCK; ver README.md para compilar TChecker." >&2
  exit 1
fi
{
  echo "# TChecker $(git -C "$TCHECKER" describe --tags 2>/dev/null || echo '?')" \
       "commit $(git -C "$TCHECKER" rev-parse --short HEAD 2>/dev/null || echo '?')," \
       "fecha $(date +%F)"
  python3 "$AQUI/generar.py" --tck "$TCK" "$@"
} | tee "$AQUI/salida-tchecker.txt"
