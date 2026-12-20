#!/usr/bin/env bash
# Arranca el banco virtual en este computador, conectado al broker de web/remoto.config.js.
# La primera vez pide la contraseña del usuario del banco y la guarda en
# ~/.labremoto/banco.env con permisos 600, fuera del repositorio. Ctrl+C lo apaga.
# Con --cambiar-clave la vuelve a pedir. Las demás opciones pasan a banco_virtual.py.
set -euo pipefail

raiz=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
datos="$HOME/.labremoto/banco.env"
cd "$raiz"

EMQX_HOST=$(sed -nE 's#.*url: "wss://([^:/"]+).*#\1#p' web/remoto.config.js)
if [[ -z "$EMQX_HOST" ]]; then
  echo "web/remoto.config.js no tiene la dirección del broker" >&2
  exit 2
fi

cambiar=no
if [[ "${1:-}" == --cambiar-clave ]]; then
  cambiar=si
  shift
fi
if [[ $cambiar == si || ! -f "$datos" ]]; then
  read -rsp "Contraseña del usuario banco1 en EMQX: " clave
  echo
  [[ -n "$clave" ]] || { echo "contraseña vacía" >&2; exit 2; }
  mkdir -p "$(dirname "$datos")"
  rm -f "$datos"  # uno que ya existiera conservaría sus permisos
  (umask 077 && printf 'EMQX_USUARIO=banco1\nEMQX_CLAVE=%s\n' "$clave" > "$datos")
fi
# Se lee como texto, sin ejecutarlo: la contraseña puede llevar cualquier signo.
EMQX_USUARIO=$(sed -n 's/^EMQX_USUARIO=//p' "$datos")
EMQX_CLAVE=$(sed -n 's/^EMQX_CLAVE=//p' "$datos")
export EMQX_USUARIO EMQX_CLAVE

if [[ ! -x .venv/bin/python ]] || ! .venv/bin/python -c "import jwt, paho.mqtt, labremoto" 2>/dev/null; then
  python3 -m venv .venv
  .venv/bin/pip install -q -e ".[remoto]"
fi
if [[ ! -x banco-pc || -n $(find firmware/lib/labcore/src firmware/src/main_pc.cpp -newer banco-pc) ]]; then
  g++ -O2 -std=gnu++17 -Ifirmware/lib/labcore/src firmware/src/main_pc.cpp \
    firmware/lib/labcore/src/*.cpp -o banco-pc
fi
exec .venv/bin/python scripts/banco_virtual.py --host "$EMQX_HOST" --programa ./banco-pc "$@"
