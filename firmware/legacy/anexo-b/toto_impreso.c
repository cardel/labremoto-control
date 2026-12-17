/*Carlos Andres Delgado 0429883
Trabajo de Grado - Laboratorio remoto y virtual
Script para calcular velocidad de motor parte contador con reset

--------------------VARIABLES---------------
u[0] = Estado actual entrada de enconder
u[1] = Estado anterior entrada de enconder
u[2] = Estado actual frecuencia de referencia 1Hz
u[3] = Estado anterior frecuencia de referencia 1Hz.
u[4] = Salida de conteo anterior
u[5] = Salida de conteo total anterior
y[0] = Salida de conteo (Se incrementa y resetea en cada ciclo de 1Hz)
y[1] = Valor de salida cuando se termina el conteo (Valor final)
/*
#include <math.h>
#include <stdlib.h>
#ifndef MODEL
#include <scicos/scicos_block4.h>
#endif

void toto(scicos_block *block,int flag)
{
       //Entrada y salida
       double *u;
       double *y;

       y=GetRealOutPortPtrs(block,1);
       u=GetRealInPortPtrs(block,1);
              //Reset del contador cuando hay flanco en onda 1Hz
              if ((u[2] == 1) && (u[3] == 0))
              {
                     y[0] = 0;
                     //Cuando hay reset la salida toma la salida anterior
                     y[1] = u[4];
              }
              else
              {
                     //Cuenta si hay flanco en onda A de lo contrario mantenga
                     if((u[0] == 1) && (u[1] == 0))
                     {
                            y[0] = u[4] + 1;
                     }
                     else
                     {
                            y[0] = u[4];
                     }
                     //Mantener salida
                     y[1] = u[5];
              }
}
