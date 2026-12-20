#!/usr/bin/env bash
# Arma los paquetes de terceros que usa la pagina y los deja en web/vendor/
# con sus licencias, para que la pagina no dependa de un CDN. Las versiones
# quedan fijadas en package-lock.json. Se corre tras `npm ci` y el resultado
# se versiona.
#   avr8js          simulador del ATmega328P (MIT, Uri Shaked / Wokwi)
#   @wokwi/elements placa Arduino Uno y LED como elementos web (MIT), con lit
#                   (BSD-3-Clause, Google)
#   mqtt            cliente MQTT.js para la pestana Remoto (MIT)
#   katex           ecuaciones de la pestana Remoto (MIT), solo con fuentes woff2
#   firebase        ingreso con Google o GitHub en la pestana Remoto (Apache-2.0)
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"
cd "$raiz"
nm="$raiz/node_modules"
dest="$raiz/web/vendor"
mkdir -p "$dest"
esb="$nm/.bin/esbuild"

"$esb" --bundle --minify --format=iife --global-name=AVR8js --target=es2018 \
  "$nm/avr8js/dist/esm/index.js" --outfile="$dest/avr8js.min.js" --log-level=warning
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cat >"$tmp/elementos.js" <<'JS'
import "@wokwi/elements/dist/esm/arduino-uno-element.js";
import "@wokwi/elements/dist/esm/led-element.js";
JS
NODE_PATH="$nm" "$esb" --bundle --minify --format=iife --target=es2018 \
  "$tmp/elementos.js" --outfile="$dest/wokwi-elements.min.js" --log-level=warning \
  --resolve-extensions=.js --alias:@wokwi/elements="$nm/@wokwi/elements"

cp "$nm/mqtt/dist/mqtt.min.js" "$dest/mqtt.min.js"
for f in firebase-app-compat firebase-auth-compat; do
  sed '/^\/\/# sourceMappingURL=/d' "$nm/firebase/$f.js" >"$dest/$f.js"
done

rm -rf "$dest/katex"
mkdir -p "$dest/katex/fonts"
cp "$nm/katex/dist/katex.min.js" "$dest/katex/"
cp "$nm"/katex/dist/fonts/*.woff2 "$dest/katex/fonts/"
# Todos los navegadores que corren la pagina leen woff2: se quitan las demas fuentes.
sed -E 's/,url\([^)]*\.(woff|ttf)\) format\("[a-z]+"\)//g' "$nm/katex/dist/katex.min.css" >"$dest/katex/katex.min.css"
cp "$nm/katex/LICENSE" "$dest/LICENSE.katex"

cp "$nm/avr8js/LICENSE" "$dest/LICENSE.avr8js"
cp "$nm/mqtt/LICENSE.md" "$dest/LICENSE.mqtt"
cp "$nm/@wokwi/elements/LICENSE" "$dest/LICENSE.wokwi-elements"
cp "$nm/lit/LICENSE" "$dest/LICENSE.lit"
# El paquete de Firebase no trae el texto de su licencia, la misma de este repositorio.
cp "$raiz/LICENSE" "$dest/LICENSE.firebase"
{
  echo "Paquetes de terceros incluidos en esta carpeta (generados por scripts/vendorizar_web.sh)."
  echo
  for p in avr8js @wokwi/elements lit lit-html lit-element @lit/reactive-element mqtt katex firebase; do
    v="$(node -p "require('$nm/$p/package.json').version" 2>/dev/null || echo '?')"
    l="$(node -p "require('$nm/$p/package.json').license" 2>/dev/null || echo '?')"
    echo "- $p $v, licencia $l"
  done
} >"$dest/VERSIONES.md"
ls -l "$dest"
