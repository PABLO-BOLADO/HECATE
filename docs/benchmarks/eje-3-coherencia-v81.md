# Eje 3 · coherencia · los tres denominadores

> **Cifra:** tejido **0,5000**; router **0,1667**. Nivel: **`manifiesta parcial`** — pero solo con
> dos de los tres denominadores.
>
> Fuente: `examples/manifestacion-v81.json` → `ejes.coherencia` · R80 (ADR 0109).
> Cuello: **reparto** — se tocan 3 células de 6 y se aprovecha 1 de esas 3.

## 1 · Los tres cocientes, y por qué hay tres

R80 define la coherencia como `utilizado / disponible`. En este sistema hay **tres** formas de leer
«utilizado», y **dan tres respuestas distintas**:

| lectura | tejido | router | qué mide |
| --- | ---: | ---: | --- |
| **consultadas / disponible** | **0,5000** | 0,1667 | cuántas células se **tocan** |
| usadas / disponible | 0,1667 | 0,1667 | lectura literal del ADR 0109 |
| **usadas / consultadas** | **0,3333** | **1,0000** | cuánto de lo tocado **acaba en la respuesta** |

## 2 · La que se publica como cifra, y por qué

**`consultadas / disponible` = 0,5000**, contra 0,1667 del router. Es la lectura que el ADR 0109
declara como la cifra de R80 y la que se compara con el umbral de 0,5.

- El tejido consulta **3 de 6** células.
- El router consulta **1 de 6**.

## 3 · La que dice la verdad incómoda

**`usadas / consultadas` = 0,3333** contra **1,0000**.

El router toca **una** célula y **la usa**. El tejido toca **tres** y **usa una**: consulta dos de
más en cada tarea.

**El 0,5000 premia tocar; el 0,3333 penaliza no aprovechar.** Y el segundo es el que señala el
cuello de agregación del eje 1: consultar tres y agregar por voto es gastar sin componer.

## 4 · La lectura literal que **no** separa

`usadas / disponible` da **0,1667 para los dos**. Es la lectura literal del ADR 0109 y **no
distingue** al tejido del router: los dos acaban usando una célula de las seis.

Se publica porque es la que el ADR dice, y con ella el eje **no se separaría**. Decirlo es parte del
resultado: si solo se publicara el 0,5000, parecería que el eje funciona en las tres lecturas.

## 5 · El cuello, con nombre

> *«reparto: el tejido toca 3 células de 6 (0,5) pero solo aprovecha 1 de esas 3 (0,3333); la
> coherencia literal del ADR da 0,1667 para los dos, o sea que el eje no los separa por sí solo»*

Dos problemas distintos:

1. **Reparto**: 3 de 6 células disponibles. Con dos `Specialist` en el pool y una petición a la vez,
   3 es el techo.
2. **Aprovechamiento**: 1 de 3 consultadas. El consenso descarta dos respuestas por tarea.

El primero lo mueve el pool; el segundo, la composición. Ninguno lo mueve el bus.

## 6 · Lo que este eje no puede declarar

**`manifiesta` en las tres lecturas.** Una sola de las tres es `manifiesta` (0,5), una es paridad
(0,1667) y una es donde está el cuello (0,3333).

Publicar solo el 0,5 sería elegir el numerador que conviene; publicar solo el 0,3333 sería elegirlo
en el otro sentido. **Los tres viajan juntos**, y por eso están en el artefacto.

## 7 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-manifestacion-v81.py
jq '.ejes.coherencia.los_tres_denominadores' examples/manifestacion-v81.json
```
