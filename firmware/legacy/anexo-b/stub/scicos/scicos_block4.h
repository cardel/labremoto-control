/* Stub minimo de scicos_block4.h para compilar y probar los bloques del
 * anexo B fuera de Scilab/Scicos. Solo define lo que usan toto y coto:
 * el tipo scicos_block y las macros de acceso a puertos reales, con la
 * misma forma que en Scicos 4 (puertos numerados desde 1). */
#ifndef SCICOS_BLOCK4_STUB_H
#define SCICOS_BLOCK4_STUB_H

typedef struct {
    int nin;
    int nout;
    void **inptr;
    void **outptr;
} scicos_block;

#define GetRealInPortPtrs(blk, x)  ((double *)((blk)->inptr[(x) - 1]))
#define GetRealOutPortPtrs(blk, x) ((double *)((blk)->outptr[(x) - 1]))

#endif
