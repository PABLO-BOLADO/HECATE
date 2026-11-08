# ADR 0145 · El descomponedor no adivina piezas: las lee del banco

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 87
- **Reglas**: R117, R14

## Contexto

`ComposicionPorPasos` necesitaba saber en qué piezas se parte una tarea. La tentación es escribir un
descomponedor heurístico: partir el enunciado por comas, por «y», por saltos. Eso mide **la
heurística**, no la composición.

La diferencia importa. Si el descomponedor parte mal, la composición falla y el banco parece malo. Si
parte bien pero por casualidad del formato del enunciado, la ganancia no se transfiere a una tarea
escrita de otra manera. En los dos casos el número no significa lo que dice.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · heurística sobre el enunciado | mide la heurística; el resultado no se transfiere |
| **B** · un modelo pequeño que descompone | añade una inferencia no medida y no reproducible sin GPU |
| **C** · la descomposición viene **en el banco** | **elegida** |

## La decisión

Cada tarea del banco lleva su partición escrita a mano:

```json
{
  "id": "m07",
  "enunciado": "…",
  "referencia": "…",
  "piezas": [
    {"paso": 1, "texto": "…", "referencia": "…", "keywords": ["…"]},
    {"paso": 2, "texto": "…", "referencia": "…", "keywords": ["…"]},
    {"paso": 3, "texto": "…", "referencia": "…", "keywords": ["…"]}
  ]
}
```

Y el campo `fuente_de_piezas` del artefacto vale **`banco`**, nunca `heuristica`. Si vale
`heuristica`, la medición no cuenta como composición y se declara así.

Tres condiciones sobre la partición, comprobadas por `check-banco-componible.py`:

| condición | por qué |
| --- | --- |
| ≥3 piezas por tarea | con 2 piezas hay una concatenación, no una composición |
| cada pieza tiene `paso` contiguo desde 1 | una partición desordenada no permite la ablación de orden |
| ninguna pieza sola produce la referencia | es la definición de componible del ADR 0144 |

## Consecuencias

- La **ablación de orden** es posible y obligatoria: se permutan las piezas y, si permutar **no**
  degrada, lo que gana no es la composición sino la longitud de la respuesta. Ese control decide el
  veredicto.
- Quien escriba un banco nuevo tiene que escribir la partición. Es trabajo, y es el trabajo.
- La heurística sigue existiendo en el código como *fallback* para bancos sin `piezas`, pero el
  artefacto lo declara y el gate lo ve.
