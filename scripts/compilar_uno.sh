#!/usr/bin/env bash
# Compila el firmware para Arduino Uno (pio run -e uno) y copia el .hex a la
# pagina: web/firmware/uno.hex y web/firmware/uno_hex.js (el mismo texto en
# una variable global, para que la pagina abra tambien desde el disco).
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"
pio="$(command -v pio || echo "$HOME/.local/bin/pio")"
(cd "$raiz/firmware" && "$pio" run -e uno)
mkdir -p "$raiz/web/firmware"
cp "$raiz/firmware/.pio/build/uno/firmware.hex" "$raiz/web/firmware/uno.hex"
python3 - "$raiz/web/firmware/uno.hex" "$raiz/web/firmware/uno_hex.js" <<'PY'
import json, sys
texto = open(sys.argv[1], encoding="ascii").read()
with open(sys.argv[2], "w", encoding="ascii") as f:
    f.write("// Generado por scripts/compilar_uno.sh desde firmware/src/main_uno.cpp\n")
    f.write("window.FIRMWARE_UNO = " + json.dumps(texto) + ";\n")
PY
echo "escrito web/firmware/uno.hex y uno_hex.js"
