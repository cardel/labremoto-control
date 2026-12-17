/* Prueba minima: llama a toto y coto con el stub de Scicos y comprueba un
 * conteo de tres flancos seguido de un reset. Las pruebas de equivalencia
 * completas estan en test/test_equivalencia. */
#include <stdio.h>
#include <scicos/scicos_block4.h>

void toto(scicos_block *block, int flag);
void coto(scicos_block *block, int flag);

int main(void) {
    double u[6] = {0}, y[2] = {0};
    void *in[1] = {u}, *out[1] = {y};
    scicos_block b = {1, 1, in, out};
    /* senal A: 0 1 0 1 0 1, sin reset */
    int a[] = {0, 1, 0, 1, 0, 1};
    double aprev = 0;
    for (int k = 0; k < 6; ++k) {
        u[0] = a[k]; u[1] = aprev; u[2] = 0; u[3] = 0; u[4] = y[0]; u[5] = y[1];
        toto(&b, 1);
        aprev = a[k];
    }
    /* flanco de reset: y[1] toma la cuenta */
    u[0] = 1; u[1] = 1; u[2] = 1; u[3] = 0; u[4] = y[0]; u[5] = y[1];
    toto(&b, 1);
    double uc[4] = {1, y[1], 0, 1}, yc[1] = {0};
    void *inc[1] = {uc}, *outc[1] = {yc};
    scicos_block c = {1, 1, inc, outc};
    coto(&c, 1);
    printf("toto: y0=%g y1=%g  coto: y=%g\n", y[0], y[1], yc[0]);
    int ok = (y[0] == 0 && y[1] == 3 && yc[0] == 3.0 / 5);
    puts(ok ? "prueba_minima: OK" : "prueba_minima: FALLA");
    return ok ? 0 : 1;
}
