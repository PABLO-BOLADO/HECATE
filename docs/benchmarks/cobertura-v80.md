# Cobertura · tareas resueltas por unidad de cómputo total

- **Fecha:** 2026-11-07
- **Tickets:** T43–T44
- **Reglas:** R79 · [ADR 0109](../adr/0109-holistic-intelligence.md)
- **Reproducir:** `python scripts/measure-holistic-intelligence.py`
- **Datos:** `examples/holistic-v80.json`

## 1 · La métrica, y por qué el denominador es el cómputo total

$$\text{cobertura} = \frac{\text{tareas resueltas}}{\text{tokens gastados en TODAS las tareas}}
\times 1000$$

**El denominador son todas las tareas, no solo las resueltas.** La primera versión de este informe
dividía por los tokens de las tareas resueltas, y daba un resultado **falso**:

| versión | tejido | router | conclusión |
| --- | ---: | ---: | --- |
| dividir por tokens de las **resueltas** | 43,80 tok/tarea | 104,08 tok/tarea | «el tejido gana» — **falso** |
| dividir por tokens **totales** | **1,2215** tareas/1 000 tok | **9,6079** | el router gana 7,9× |

**Por qué la primera mentía:** dividir por el cómputo de las resueltas premia **fallar barato**. Una
regla que resuelve una tarea con diez tokens y falla cuarenta sale con una media de 10 y parece
excelente. El sesgo de selección del denominador es exactamente el tipo de cifra bonita que R11
obliga a publicar cuando aparece — y se publica aquí.

## 2 · La cifra correcta

| | tejido (consenso de 3) | router (1 célula) |
| --- | ---: | ---: |
| tareas resueltas (≥0,70) | **15** de 140 | **37** de 140 |
| tokens gastados (todas) | **12 280** | **3 851** |
| **tareas por 1 000 tokens** | **1,2215** | **9,6079** |

**El router gana 7,87×.** Consultar tres células cuesta 3,19× el cómputo y resuelve 0,41× las tareas.

## 3 · El requisito de las cinco muestras

R79 exige que la célula **no pueda resolver la tarea con 5 muestras**, para descartar que acierte por
suerte. Ese requisito **no se cumple aquí al pie de la letra**: hay **una** respuesta medida por
célula y tarea (840 filas). Se declara, y se explica qué hace la cifra:

- Con **cinco** muestras la célula acertaría **más**, así que el tejido ganaría **menos**.
- Por tanto el recuento de cobertura del tejido es una **cota superior**, no una estimación.
- La cifra del router **no se ve afectada** (es la misma regla con una muestra).

**Consecuencia:** si con una muestra el tejido ya pierde 1,2215 contra 9,6079, con cinco pierde más.
**El nivel `no manifiesta` no depende del requisito pendiente.**

## 4 · Qué haría falta para que manifestara

Una regla de coordinación cuyo resultado **no** sea elegir una de las k respuestas, sino **producir
una que ninguna dio**. Componer ya lo hace (los bancos ciegos dan 3 y 1 donde la célula da 0), pero
solo cuando las dos respuestas parciales son complementarias.

**Con el juez actual, el techo está en la selección**, y la selección no puede superar al mejor
candidato sin una referencia. Ese es el cuello declarado del eje de capacidad, compartido con este.
