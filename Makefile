# Tareas del repositorio. La pagina web no necesita paso de construccion
# para el visitante: lo que generan estos objetivos se versiona.
PY ?= .venv/bin/python
PIO ?= $(shell command -v pio || echo $(HOME)/.local/bin/pio)

.PHONY: web modelo wasm uno vendor pruebas firmware probar-web

# Regenera todo lo que la pagina carga: modelos, encabezado del firmware,
# WebAssembly, .hex del Uno y paquetes de terceros.
web: modelo wasm uno vendor

modelo:
	.venv/bin/labremoto-exportar
	$(PY) scripts/generar_modelo_firmware.py

wasm:
	bash scripts/compilar_wasm.sh

uno:
	bash scripts/compilar_uno.sh

vendor:
	npm ci --no-audit --no-fund
	bash scripts/vendorizar_web.sh

firmware:
	cd firmware && $(PIO) test -e native && $(PIO) test -e native_float
	cd firmware && $(PIO) run -e native -e native_escenario -e uno

pruebas: firmware
	$(PY) scripts/generar_modelo_firmware.py --comprobar
	$(PY) -m pytest --cov=labremoto
	cd firmware && ../$(PY) herramientas/prueba_punta_a_punta.py --stdio

# Capturas en figuras/web_*.png y comprobacion de la consola con chromium.
probar-web:
	node scripts/probar_web.mjs
