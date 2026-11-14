# ADR 0216 · Decisión de release: `v4.3.13`, no `v4.4.0`

- **Estado:** Aceptado
- **Fecha:** 2026-11-13
- **Ronda:** 95 · fase 9 (T81–T86)
- **Reglas:** R38, R28, R11, R122, R124, R126, R127
- **Política aplicada:** [ADR 0069](0069-release-policy.md) · las tres condiciones C1, C2 y C3

## 1 · La cifra, sin que nadie la interprete

```
capacidad frente al release anterior · Regla 38
  linea base                 64.74 %  <- v4.1.0
  hoy, mismos umbrales       62.36 %
  hoy, umbrales del ADR 0066 69.27 %

  delta del SISTEMA          -2.38 puntos  (minimo 2.00)
  delta de DEFINICION        +6.91 puntos  (no cuenta para R38)
```

| condición del ADR 0069 | exigido | medido | ¿cumple? |
| --- | --- | --- | :---: |
| **C1** · capacidad de sistema ≥ 70 % | 70,00 | **62,36** | **no** |
| C2 · `interfaces_de_primera` ≥ 0,60 | 0,60 | **1,000** | sí |
| C3 · `ttft` < 150 ms y cascada ≤ 25 tok | — | cumple | sí |

**No hay lectura de la regla que convierta −2,38 en +2,00.** R38 exige **+2,00 de sistema** por
release o el release **no se emite como minor**.

## 2 · Las dos cifras son correctas, y miden cosas distintas

Esto es lo que hay que entender antes de discutir el número:

| qué | valor | qué mide |
| --- | ---: | --- |
| capacidad **vigente** | **69,27** | el trabajo de esta ronda, con los umbrales del ADR 0066 |
| capacidad con los umbrales de la **`v4.1.0`** | **62,36** | lo mismo con la vara del release anterior |
| **delta de definición** | **+6,91** | renegociar umbrales **no** es una mejora del binario |
| **delta de sistema** | **−2,38** | lo que el sistema ganó de verdad desde la `v4.1.0` |

**Un delta de definición positivo con un delta de sistema negativo es exactamente lo que R38 existe
para no premiar.** Publicar solo 69,27 y llamar minor a la ronda sería contar la vara como producto.

## 3 · Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · `v4.4.0` porque la capacidad subió **+0,75** | R38 pide **+2,00 de sistema**; y el sistema va **−2,38**. 0,75 < 2,00 y −2,38 < 2,00: no hay lectura que lo salve |
| **B** · `v4.4.0` porque la ronda encontró el cuello del eje | encontrarlo es valioso y **no es capacidad**: el eje pasó de 0,3750 a 0,5000 porque se terminó de medir, no porque el tejido mejorara (empata 11-11) |
| **C** · `v4.4.0` porque Σ pasos mínimos bajó a 0,6727 | bajó porque la rejilla del eje se hizo más fina. **Un paso más fino es un paso más barato, no más cerca del objetivo** |
| **D** · no emitir release | el trabajo está hecho, publicado y medido; R28 pide emitir con el backlog gestionado |
| **E** · emitir `v4.3.13` (parche) con lo medido y lo falsado | **elegida** |

**La opción A es la trampa de siempre con otra ropa:** «la cifra subió» cuando la cifra que sube es la
vigente y la que decide es la de sistema. En la ronda 87 la excusa era «el instrumento mejoró»; en la
88 «el proceso mejoró»; aquí sería «el eje se midió mejor». Las tres son ciertas y **ninguna es
capacidad**.

## 4 · La decisión

**`v4.3.13`.** Un parche que publica:

1. **El eje de capacidad medido sobre el banco entero**: `0,3750 → 0,5000` sobre **140** tareas en vez
   de 8, con **0 generaciones** ([ADR 0213](0213-el-eje-se-cobra-con-el-banco-entero.md)).
2. **Que el tejido EMPATA** (11 contra 11) y **pierde en las 7 categorías**, entre −0,0466 y −0,1162.
   La subida de la cifra es haber medido bien un empate, **no** haber ganado nada.
3. **Las nueve palancas del formato, todas con neto negativo**, de **−0,158999** a **−0,274243**
   ([ADR 0212](0212-formato-neto-negativo.md)).
4. **El formato F3 medido sobre las 140**: neto **−0,219340**, peor que la cota superior de la fase 4.
5. **Tres predicciones falsadas** con su tabla: P2 (−154,19 %), P4 (+175,50 tokens) y P5 (−0,219340).
6. **Dos reglas nuevas**: **R164** (un neto no positivo no se cablea, paso 143) y **R167** (el eje se
   cobra con la cobertura del banco entero, paso 145).
7. **Que los dos ítems nombrados para el minor tienen la fuente retirada**
   ([ADR 0214](0214-las-condiciones-del-minor.md)): suman 3,8262 de margen y **ninguno se cobra**.
8. **Que por primera vez el software supera al hardware en margen**: 3,9836 contra 3,3333, a 0 USD
   ([ADR 0215](0215-el-hardware-no-se-compra.md)).

**Una ronda que emite parche y publica cuatro ADR.** El número mide **capacidad**; el trabajo se
publica en el `CHANGELOG`.

## 5 · Lo que este ADR NO hace

- **No mueve R38.** Los +2,00 siguen siendo +2,00, y la base sigue en 68,92.
- **No mueve el objetivo de 70,92.** Faltan **1,65** desde donde estamos y **2,40** desde la base.
- **No etiqueta sin volver a pasar la puerta.** La `v3.9.0-rc1` se etiquetó sin hacerlo y dejó cuatro
  tests rojos en `main`: la etiqueta se pone **después** de `verify.sh` en verde sobre el commit.
- **No cierra los tickets con fuente retirada como si estuvieran disponibles.** Se publican
  `propuesta_con_ADR` con su comando, que es el estado legal de R51 y R124.

## 6 · Lo que la ronda 96 tiene que hacer, con nombre y comando

1. **Ejecutar la rampa de `tareas_compuestas_resueltas`** — margen **3,9836**, **no bloqueada por
   hardware**, y es la única palanca medida que puede dar más de los 1,65 que faltan:
   `.venv/Scripts/python.exe scripts/rampa-minor-v96.py --item tareas_compuestas_resueltas`
2. **Re-medir `tokens_por_tarea` y `calidad_del_banco`** con el juez vigente, para saber si su margen
   (1,8590 y 1,9672) existe fuera de la aritmética.
3. **Cerrar el hueco de la calibración** (cota **0,8** puntos):
   `.venv/Scripts/python.exe scripts/rampa-calibracion-v96.py`
4. **Conseguir la firma de la hoja ciega de `creatividad`** (0 de 20, R125): no la puede poner el
   sistema.

## 7 · Lo que deja dicho

1. **Una cifra puede subir 0,75 y no ser un minor.** Lo que decide es el delta de **sistema**, y va
   en la dirección contraria.
2. **Publicar el delta de definición al lado del de sistema es lo único que impide contarlo.** +6,91
   es real y no es una mejora.
3. **Un parche que publica cuatro ADR es una ronda que trabajó.** El número mide capacidad; el trabajo
   se lee en el `CHANGELOG`, no en la etiqueta.
