# Agregación · componer o elegir · ronda 83

- **Ticket**: T31, T38 del prompt 83 reformulado
- **Reglas**: R42, R49, R93, R95, R92
- **ADR**: [`0127-aggregation-composes.md`](../adr/0127-aggregation-composes.md)
- **Artefacto**: `examples/coherencia-v83.json` · reproducible con `scripts/measure-coherencia-v83.py`
- **Código medido**: `python/hecate/runtime/agregacion.py`

## 1 · Qué se mide y con qué

**Las 840 respuestas ya volcadas** en `examples/emergence-raw-v2.json` —6 células × 140 tareas—,
el **juez de tres componentes**, y los **dos bancos ciegos sellados** de la ronda 82
(`a64c19bf7e6b…`, 80 tareas; `40b883d4cb85…`, 60 tareas). **Ninguna llamada a ningún modelo.**

$$\text{coherencia} = \frac{\text{supervivientes}}{\text{consultadas}}$$

`supervivientes` = células consultadas cuyo **contenido contribuye** a la respuesta final. `consultadas` = 3.
Suelo 0, techo 1.

## 2 · Los cuatro métodos

| método | qué hace | coste |
| --- | --- | --- |
| `seleccion` | la de mayor confianza declarada. **Es lo que hace hoy la arquitectura** | 0 |
| `consenso_numerico` | voto sobre la **última cifra** de cada respuesta | **0** |
| `consenso_textual` | voto sobre el texto normalizado completo | **0** |
| `union_corroborada` | concatena los fragmentos que **otra célula también respalda** | **0** |

**Ninguno llama a un modelo.** Componer cuesta **cero generaciones adicionales**: son reglas sobre
respuestas que ya existen y que ya se pagaron.

## 3 · Los resultados

### Banco ciego 1 · 80 tareas

| método | superv./tarea | coherencia | % tareas que componen | resueltas | cobertura |
| --- | ---: | ---: | ---: | ---: | ---: |
| `seleccion` | 1,000 | **0,3333** | **0,0 %** | 41 | 5,4952 |
| `consenso_numerico` | **1,650** | **0,5500** | **38,8 %** | **41** | **5,4952** |
| `consenso_textual` | 1,150 | 0,3833 | 13,8 % | 41 | 5,4952 |
| `union_corroborada` | 1,450 | 0,4833 | 33,8 % | 33 | 4,4230 |

### Banco ciego 2 · 60 tareas

| método | superv./tarea | coherencia | % tareas que componen | resueltas | cobertura |
| --- | ---: | ---: | ---: | ---: | ---: |
| `seleccion` | 1,000 | **0,3333** | **0,0 %** | **17** | **3,0368** |
| `consenso_numerico` | 1,250 | 0,4167 | 21,7 % | 17 | 3,0368 |
| `consenso_textual` | 1,217 | 0,4056 | 20,0 % | 17 | 3,0368 |
| `union_corroborada` | **1,317** | **0,4389** | **30,0 %** | 15 | 2,6795 |

## 4 · Lo que esto dice, sin adornos

**1 · Componer sube la coherencia y no cuesta nada.**

`seleccion` da **0,3333** en los dos bancos, que es exactamente $1/3$: sobrevive una de tres, siempre.
Es el suelo estructural de la selección. `consenso_numerico` sube a **0,5500** en el banco 1 **con los
mismos 41 aciertos y los mismos 7 461 tokens**.

**Es la primera mejora del proyecto que no paga nada.** No hay generación adicional, no hay tokens
adicionales, no hay umbral relajado: la misma entrada, más contribuciones en la salida.

**2 · Componer NO sube la cobertura.**

En el banco 1, `consenso_numerico` da **5,4952** frente a **5,4952** de la selección: **idéntico**. En
el banco 2, `union_corroborada` **baja** a 2,6795 y pierde dos tareas resueltas (17 → 15).

**El motivo es que componer arregla la coherencia, no el acierto.** Si las tres células se equivocan
igual, el consenso **corrobora el error con más confianza**. La composición hace que la respuesta final
esté mejor respaldada, no que sea más correcta.

**3 · `union_corroborada` produce código incorrecto en el banco 1.**

Medido en la prueba de humo: para una tarea de código cuya referencia es `for i in range(10):`, la
unión de fragmentos corroborados emite **`print(i)`**. El fragmento `print(i)` aparece en las dos
respuestas y es la única cláusula que ambas comparten; el `for` se pierde en el empalme.

**La unión de fragmentos no es composición de programas.** Funciona en texto prosaico y destruye
estructura sintáctica. Se publica como método **medido y descartado**, no como candidato.

## 5 · El control negativo, y los dos que no valen

Se probaron **tres** controles. **Sólo uno discrimina**, y los otros dos se publican porque un control
que no distingue un instrumento vivo de uno muerto es un hallazgo, no un detalle.

| control | qué destruye | banco 1 | banco 2 | desenlace |
| --- | --- | --- | --- | --- |
| **ablación** | se quita la composición y se vuelve a selección | 0,5500 → **0,3333** | 0,4389 → **0,3333** | **`efecto real`** |
| orden barajado | el orden de las respuestas | 0,5500 → 0,5500 | 0,4389 → 0,4389 | `artefacto` |
| respuestas de otra tarea | que las respuestas sean de la tarea | 0,5500 → 0,5500 | 0,4389 → 0,4389 | `artefacto` |

**Los dos que fallan, fallan por el mismo motivo estructural:** la coincidencia entre células es una
propiedad **del par de células**, no de la tarea ni del orden. Dos modelos que coinciden en una tarea
coinciden en otra. **Un control que no puede destruir el supuesto no valida nada.**

**El que vale es la ablación**, y da exactamente el suelo: **0,3333**. Quitar la composición devuelve
el eje a $1/3$.

> El control que el prompt proponía —barajar el orden— **no funciona**, y se demuestra con la cifra.

## 6 · Veredicto de R93

**R93 exige `coherencia ≥ 2/3` en al menos el 50 % de las tareas.**

| banco | mejor coherencia | umbral | % de tareas que componen | umbral | ¿cumple? |
| --- | ---: | ---: | ---: | ---: | --- |
| ciego-1 | **0,5500** | 0,6667 | **38,8 %** | 50 % | **no** |
| ciego-2 | **0,4389** | 0,6667 | **30,0 %** | 50 % | **no** |

**R93 no se cumple, y se publica con la cifra.** Nivel del eje: **`manifiesta parcial`**.

Lo que sí se ha demostrado:

- **La composición existe, se mide y funciona**: la coherencia pasa de 0,3333 a 0,5500 **sin coste**.
- **El techo de este pool está por debajo de 2/3.** Con seis células que discrepan en la mayoría de
  las tareas, que dos coincidan es lo máximo que se puede pedir sin una generación de síntesis.
- **Llegar a 2/3 exige síntesis**, que cuesta una generación por tarea. Eso es lo que queda declarado
  como `propuesta_con_ADR` en el ADR 0127, con su coste y su condición de desbloqueo.

## 7 · La lectura

> **Componer es gratis y no basta.** El tejido puede subir su coherencia un 65 % relativo
> (0,3333 → 0,5500) sin gastar un token más, y **sigue perdiendo la cobertura 2,4× contra el router**
> (5,4952 frente a 13,0678). Las dos cosas son verdad a la vez y las dos se publican.

La premisa del proyecto no se refuta con esto: **se acota**. La superioridad por suma existe y ahora
se manifiesta parcialmente. La superioridad por **intersticio** —la que exige que la coordinación
produzca algo que ninguna célula tiene— **sigue sin manifestarse**, porque corroborar no es sintetizar.
