# Cierre de la fase 3 · la creatividad se midió, dos rondas después

> Ronda 88. Ocho tickets: el adaptador, el sello, 120 generaciones, célula sola, tejido, P4, la
> tabla por tarea y el acta.

## Los ocho tickets

| ticket | estado | artefacto | est. h | real h | desvío |
| --- | --- | --- | ---: | ---: | ---: |
| **T35** · el adaptador de creatividad | `cerrado` | [`measure-banco-creatividad.py`](../../scripts/measure-banco-creatividad.py) | 0,5 | 1,0 | **+100 %** |
| **T36** · verificar el sello | `cerrado` | [`measure-banco-creatividad.py`](../../scripts/measure-banco-creatividad.py) | 0,5 | 0,5 | 0 % |
| **T37** · 120 generaciones | `cerrado` | [`creatividad-raw-v87.json`](../../examples/creatividad-raw-v87.json) | 0,2 | 0,3 | +50 % |
| **T38** · ¿alguna célula sola llega a 0,70? | `cerrado` | [`creatividad-medida-v88.json`](../../examples/creatividad-medida-v88.json) | 0,5 | 0,5 | 0 % |
| **T39** · el tejido | `cerrado` | [`creatividad-medida-v88.json`](../../examples/creatividad-medida-v88.json) | 0,5 | 0,5 | 0 % |
| **T40** · contraste de P4 | `cerrado` | [`creatividad-medida-v88.md`](../benchmarks/creatividad-medida-v88.md) | 0,5 | 0,5 | 0 % |
| **T41** · tabla por tarea | `cerrado` | [`creatividad-medida-v88.json`](../../examples/creatividad-medida-v88.json) | 0,5 | 0,5 | 0 % |
| **T42** · consolidar | `cerrado` | [`creatividad-medida-v88.md`](../benchmarks/creatividad-medida-v88.md) | 0,5 | 0,5 | 0 % |

**Total: 3,7 h estimadas, 4,3 reales (+16 %).**

## T35 · la premisa del ticket era falsa, y lo era en el buen sentido

El prompt decía: *«`scripts/measure-banco-creatividad.py --reanudar` (**no existe: hay que
escribirlo**)»*. **Existe desde la ronda 87** ([ADR 0147](../adr/0147-creativity-measured.md)), y es
un adaptador fino sobre `measure-emergence.py`. Lo que faltaba no era el script: eran las
generaciones.

Se usó el que había. Escribir otro habría dado **dos medidores para el mismo banco**, que es el
error que el ADR 0149 prohíbe.

Lo que sí hubo que arreglar es un defecto real del adaptador: **no traducía `categoria`**, y
`measure-emergence.py` la exige. La primera corrida murió con `KeyError: 'categoria'` antes de la
primera generación. Arreglado en el traductor —no en el medidor—, que es donde estaba el defecto.

## P4 · cumplida (8 de 20, pedía 3)

**Y se publica igualmente que el tejido no supera a la mejor célula.**

| medida | tejido | mejor célula | veredicto |
| --- | ---: | ---: | --- |
| aciertos ≥0,70 | **8/20** | 7/20 | tejido +1 |
| nota media | 0,6148 | **0,6434** | tejido −0,0286 |
| tareas donde gana | — | — | **0 de 20** |

Las dos lecturas son ciertas a la vez, y por eso se publican las dos. Quedarse con «8 contra 7» y
llamarlo superioridad sería el defecto que R123 persigue: elegir el número favorable. Quedarse con
«nota media peor» y llamarlo fracaso también: el tejido cruza el umbral una vez más.

**La lectura honesta: empatados dentro del ruido.** Con un solo banco y sin réplica independiente,
el nivel de R59 es `manifiesta parcial`.

## El cuello, el mismo que en la fase 2

`smollm2-360m` y `smollm2-135m`: **0 de 20** cada una. `llama-3.2-3b`: 7 de 20.

Cuando cuatro de las seis células están por debajo de 0,51 de media, componer entre ellas no supera
a la que acierta — solo la diluye. **En los tres bancos medidos esta ronda el cuello es el mismo, y
no es el hardware.**

## Lo que la fase 3 NO mueve

**La capacidad sigue en 68,92.** La creatividad no entra en la fórmula de R88. Lo que cambia:

- el banco de creatividad deja de estar `medido: false` (dos rondas después);
- hay una cifra donde antes había un hueco declarado;
- el cuello del pool queda confirmado por tercera vez, con otro banco.

## El defecto del instrumento que costó una corrida

`measure-emergence.py` perdió 20 filas en la fase 2 por un timeout sin capturar, y el cronómetro
infló dos filas a 5,4 h. Los dos arreglos se hicieron en la fase 2 y **benefician a esta fase**: la
corrida de creatividad terminó a la primera, sin filas perdidas.
