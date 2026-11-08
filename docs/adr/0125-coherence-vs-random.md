# ADR 0125 · R93 · La coherencia cuenta contribuciones supervivientes, y su suelo es cero

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R75, R80, R92, R93, R98
- **Reformula**: la definición de coherencia de la ronda 82
- **Retracta**: la lectura de [`manifestacion-v82.md`](../benchmarks/manifestacion-v82.md) §coherencia
- **Ticket**: T2 de la ronda 83

## 1 · El defecto, en una línea

**La ronda 82 publicó `coherencia = usadas / consultadas`, con `usadas` = cuántas respuestas
consultadas son idénticas a la elegida.** Como la elegida es siempre una de las consultadas, ese
cociente **no puede bajar de 1/3**, y **sube cuando el pool es más redundante**.

> **Un eje que mejora al empeorar el pool no mide aprovechamiento.**

## 2 · La aritmética, que no admite lectura

`elegir_del_tejido` devuelve una fila de `candidatas` en sus dos ramas —mayoría y desempate por
confianza—. Por tanto:

$$\text{usadas} \ge 1 \ \text{por tarea} \quad\Longrightarrow\quad
\text{coherencia}_{82} = \frac{\text{usadas}}{3} \ge \frac{1}{3} = 0{,}3333$$

| banco | tareas | consultadas | usadas | por tarea | cociente |
| --- | ---: | ---: | ---: | ---: | ---: |
| ciego-1 | 80 | 240 | 90 | 1,125 | 0,3750 |
| ciego-2 | 60 | 180 | 70 | 1,167 | 0,3889 |

Un pool de tres modelos **idénticos** llevaría el eje a **1,0000**. Un pool de tres modelos
**distintos** lo deja en **0,3333**. La cifra premia la duplicación.

## 3 · El control negativo comparaba dos distribuciones distintas

```python
if barajado == "uso":
    usadas += generador.randint(0, len(consulta))  # media 1,5 sobre 3
```

El estadístico real tiene **suelo 1,0**; el control, **media 1,5**. La resta no estima un efecto:
estima la distancia entre dos definiciones. Con la semilla 82 da $125/80 = 1{,}5625 \to 0{,}5208$,
que es exactamente la cifra publicada como «azar».

**Consecuencia dura:** para superar 0,5208 haría falta que dos de tres células dieran *texto idéntico*
en la mayoría de las tareas. **Pedir modelos distintos habría bajado el eje que se exigía subir.**

## 4 · La definición que se adopta

$$\text{coherencia} = \frac{\text{supervivientes}}{\text{consultadas}}$$

- **`supervivientes`**: respuestas consultadas cuyo **contenido contribuye** a la respuesta final.
  **No** las que coinciden con ella: coincidir es redundancia, contribuir es composición.
- **`consultadas`**: las células que se consultaron en esa tarea. Denominador de 3, no de 6: lo que
  se juzga es **qué se hace con lo que se pagó**, no qué fracción del pool se tocó.

### Rango estructural, y qué significa cada valor

| supervivientes | coherencia | lectura |
| ---: | ---: | --- |
| 0 de 3 | **0,0000** | la agregación no usa ninguna: composición rota |
| 1 de 3 | **0,3333** | la agregación usa una: **selección, no composición** ← estado del v4.3.1 |
| 2 de 3 | **0,6667** | composición parcial |
| 3 de 3 | **1,0000** | composición completa |

**El suelo es cero**, y es alcanzable: una agregación que descarte todas las respuestas consultadas
—o que responda con material ajeno— da 0. Eso es lo que faltaba: un eje que **puede caer**.

### Criterio de cumplimiento

**R93 se cumple si `supervivientes / consultadas ≥ 2/3` en al menos el 50 % de las tareas del banco.**
Es un criterio por tarea y no por media: una media de 0,67 puede salir de la mitad de las tareas con
3/3 y la otra mitad con 0/3, y eso no es composición, es dos sistemas distintos.

## 5 · El control negativo

**Se baraja el orden de las respuestas de las células** y se repite la medición. Si la coherencia no
cambia, el instrumento no está midiendo la contribución, porque el orden de las respuestas es
irrelevante para quién contribuye y **decisivo** para cualquier métrica que dependa de cuál va
primero.

Es un contraste con **el mismo estadístico y la misma distribución**, que es exactamente lo que
faltaba en la ronda 82.

## 6 · Lo que este ADR prohíbe

- **Prohibido comparar 0,3750 con la cifra nueva** como si fueran la misma vara. Son dos definiciones
  y la primera tenía suelo 1/3.
- **Prohibido declarar «manifiesta» con una media que no venga acompañada del reparto por tarea.**
- **Prohibido usar la coherencia para pedir modelos distintos o iguales.** Con esta definición el eje
  es ciego al modelo: sólo mira a la composición. La diversidad del pool se justifica por
  versatilidad, no por aquí.
- **Prohibido retirar el eje porque salga mal.** Un eje que no manifiesta es un cuello con nombre y un
  plan (R82), no un veredicto `artefacto` de la tesis.
