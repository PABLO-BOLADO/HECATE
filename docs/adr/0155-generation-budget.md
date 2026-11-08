# ADR 0155 · El presupuesto de generación se declara y se ejecuta, o es `propuesta_con_ADR`

- **Estado**: aceptado
- **Fecha**: 2026-11-08
- **Ronda**: 88
- **Reglas**: R124, R51, R12

## Contexto

Dos rondas seguidas declararon mediciones con `medido: false` por el mismo motivo escrito con
palabras distintas:

| ronda | hueco | motivo escrito |
| --- | --- | --- |
| 86 | creatividad | «exige 120 generaciones nuevas de inferencia; esta ronda no las corre» |
| 87 | composición | «240 generaciones que la ronda no corre» |
| 87 | creatividad | «120 generaciones que la ronda no corre» |

**360 generaciones diferidas dos veces con la misma excusa.** Y el banco estaba hecho: sellado,
auditado, con 0 tareas no componibles. Lo único que faltaba era generar.

El patrón es reconocible: una medición que no cabe se cierra con `medido: false`, el gesto parece
honesto —no se inventa un número— y el trabajo **no se hace**. `medido: false` es un estado legal de
R51; usarlo dos veces seguidas para lo mismo lo convierte en una forma de no medir con buena letra.

Es el mismo defecto que R51 cerró en la ronda 76 con `propuesta_con_ADR`: un estado legal que
permite aplazar el trabajo indefinidamente.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · prohibir `medido: false` | rompe R51 y obliga a inventar cifras, que es peor |
| **B** · exigir que toda medición se corra en la ronda en que se declara | imposible: una ronda no puede durar lo que dure la inferencia |
| **C** · **declarar el presupuesto con número, células y minutos, y ejecutarlo con `--reanudar`** | **elegida** |

## La decisión

1. **Toda medición que necesite inferencia declara en su ticket**: número de **generaciones**,
   **células** y **minutos estimados**. Sin esos tres números el ticket no se abre.
2. **Se ejecuta con `--solo <celda>` y `--reanudar`**, volcando **tras cada célula**. Un volcado de
   240 filas que se escribe al final es un volcado que se pierde cuando el terminal se cierra —ya
   pasó dos veces en la ronda 79.
3. **Si no cabe, `propuesta_con_ADR` con el comando literal que falta**, no con «no cabe». La
   diferencia es comprobable: un comando se pega y se ejecuta; «no cabe» no.
4. **Prohibido abrir una ronda con más de 500 generaciones pendientes.** Por encima de eso el
   presupuesto no se está gestionando: se está usando para no medir. 500 es el umbral donde una
   ronda deja de poder cerrar lo que abre.

### Por qué 500

| ronda | generaciones declaradas | ¿cerró? |
| --- | ---: | --- |
| 85 | 0 | — |
| 86 | 120 | no |
| 87 | 240 + 120 = 360 | no |
| **88** | **360** (las mismas) | **esta ronda las corre** |

360 es exactamente lo que cabe en una ronda de 5–7 semanas con el carril de datos. 500 deja margen
para una medición nueva sin que la deuda crezca. Por encima, la deuda compone.

## Consecuencias

- `docs/operations/presupuesto-generacion-v88.md` con
  `ticket | generaciones | células | estimado_min | real_min`. La última columna es la que hace que
  la estimación se pueda auditar: sin real, el estimado es una intención.
- `check-rules.py --solo-presupuesto-generacion` (paso 102) comprueba dos cosas: que el documento
  existe con las cinco columnas, y que **el total pendiente no pasa de 500**.
- **La ronda 88 no puede cerrar con las 360 en `medido: false`.** Si no se corren, el ticket es
  `propuesta_con_ADR` **con el comando literal** y la ronda lo declara en su acta. Lo que no puede
  es repetir el motivo de la 87 palabra por palabra.

## Lo que este ADR no hace

No promete que la inferencia sea rápida ni que el motor esté disponible. Si `llama-server` no
arranca, la medición no se corre y se declara con el comando — pero **entonces el motivo es «el motor
no arranca», no «no cabe en la ronda»**. Distinguir esas dos cosas es la mitad del valor de la regla.
