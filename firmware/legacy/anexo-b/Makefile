# Compila los bloques del anexo B con el stub de Scicos.
#   make            compila toto.c y coto.c (objetos) y la prueba minima
#   make impreso    intenta compilar toto_impreso.c tal como salio en el PDF
CC ?= gcc
CFLAGS ?= -std=c99 -O2 -Wall -Wextra -Wno-unused-parameter -Istub

all: toto.o coto.o prueba_minima
	./prueba_minima

%.o: %.c stub/scicos/scicos_block4.h
	$(CC) $(CFLAGS) -c $< -o $@

prueba_minima: prueba_minima.c toto.o coto.o
	$(CC) $(CFLAGS) $^ -o $@

impreso:
	-$(CC) $(CFLAGS) -c toto_impreso.c -o /dev/null

clean:
	rm -f *.o prueba_minima

.PHONY: all impreso clean
