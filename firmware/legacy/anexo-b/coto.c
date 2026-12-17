/*Carlos Andres Delgado 0429883
Trabajo de Grado - Laboratorio remoto y virtual
Script para calcular velocidad de motor parte contador con reset
*/
#include <math.h>
#include <stdlib.h>
#ifndef MODEL
#include <scicos/scicos_block4.h>
#endif

void coto(scicos_block *block,int flag)
{
       //Entrada y salida
       double *u;
       double *y;
       y=GetRealOutPortPtrs(block,1);
       u=GetRealInPortPtrs(block,1);

/*u[0] Salida FFD instante n
u[1] Entrada contadores
u[2] Salida muestra anterior
u[3] Salida FFD Instante n-1*/
//Para evitar error de signo, no aplica para cambios de velocidad
       //if(u[3]==u[0] || u[2] != -u[1]){
              if (u[0]==0)
              {
                     y[0]=u[1]/(-5);
              }
              else
                     if (u[0]==1)
                     {
                            y[0]=u[1]/(5);
                     }
                     else
                     {
                            //En caso de ambiguedad
                            y[0]=u[2];
                     }
}
