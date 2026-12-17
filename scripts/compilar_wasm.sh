#!/usr/bin/env bash
# Compila la logica del firmware (firmware/lib/labcore y lib/labweb) a
# WebAssembly para la pestana Servo de la pagina. El resultado,
# web/wasm/labservo.js, lleva el .wasm incrustado (SINGLE_FILE) para que la
# pagina abra tambien desde el disco, sin servidor. Se versiona.
#
# Requiere Emscripten: source ~/emsdk/emsdk_env.sh (o EMSDK en el entorno).
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"
if ! command -v em++ >/dev/null 2>&1; then
  # shellcheck disable=SC1091
  source "${EMSDK:-$HOME/emsdk}/emsdk_env.sh" >/dev/null 2>&1
fi
fw="$raiz/firmware/lib"
mkdir -p "$raiz/web/wasm"
em++ -O2 -std=c++17 -Wall -Wextra \
  -I"$fw/labcore/src" -I"$fw/labweb/src" \
  "$fw/labcore/src/laboratorio.cpp" "$fw/labweb/src/api_lab.cpp" \
  -sMODULARIZE=1 -sEXPORT_NAME=crearLabServo -sSINGLE_FILE=1 \
  -sENVIRONMENT=web,node -sALLOW_MEMORY_GROWTH=1 -sFILESYSTEM=0 \
  -sEXPORTED_FUNCTIONS='["_lab_reiniciar","_lab_fijar_ganancias","_lab_fijar_referencia","_lab_fijar_modo","_lab_fijar_medida","_lab_fijar_ventana_us","_lab_fijar_modelo","_lab_fijar_pulsos","_lab_fijar_retardo_motor","_lab_fijar_antisaturacion","_lab_fijar_filtro_sentido","_lab_simular","_lab_t","_lab_r","_lab_y","_lab_u","_lab_v","_lab_i","_lab_errores_cuadratura"]' \
  -sEXPORTED_RUNTIME_METHODS='["HEAPF64"]' \
  -o "$raiz/web/wasm/labservo.js"
echo "escrito web/wasm/labservo.js ($(wc -c <"$raiz/web/wasm/labservo.js") bytes, $(emcc --version | head -1 | cut -d' ' -f10))"
