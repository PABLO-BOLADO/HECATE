# Manifestación de los cuatro ejes · ronda 86

> R78 exige los cuatro ejes con nivel y cuello. Se declara **cuál se re-midió esta ronda y cuál se
> arrastra**, porque arrastrar una cifra sin decirlo es cómo una medición se convierte en una cita.

## Los cuatro ejes

| eje | cifra | nivel | re-medido en esta ronda | cuello |
| --- | ---: | --- | --- | --- |
| **capacidad** (solo-tejido) | 0,4444 | `manifiesta parcial` | **no** — se arrastra de `v4.3.3` | el juez, ya corregido; falta re-medir el eje |
| **cobertura/coste** | **0,4410** | `manifiesta parcial` | **sí** | la cobertura sigue 3,5× por debajo del router |
| **coherencia** | 0,3262 | `no manifiesta` | **sí**, con la síntesis | no converge: el pool corrobora el error igual que el acierto |
| **versatilidad** | 0,0000 | `no manifiesta` | **no** — bloqueada (R85) | el segundo `Specialist` está bloqueado por hardware |

## Qué cambió respecto a `v4.3.3`

| eje | `v4.3.3` | ronda 86 | Δ | causa |
| --- | ---: | ---: | ---: | --- |
| capacidad | 0,4444 | 0,4444 | 0 | no re-medido |
| cobertura/coste | 0,4205 | **0,4410** | **+0,0205** | el numerador del eje usa la síntesis |
| coherencia | 0,3262 | 0,3262 | 0 | la síntesis no converge |
| versatilidad | 0,0000 | 0,0000 | 0 | bloqueada por hardware |

**Un eje sube, tres se quedan, ninguno se cierra.** Es el reparto que la ronda tenía que producir: si
los cuatro se hubieran movido a la vez, algo se habría movido sin medirse.

## La coherencia, con el número que se niega a subir

`sintesis_por_tipo` da **0,3262** frente a los **0,3333** de la selección. Baja.

El motivo es el mismo que en la ronda 85 y se repite aquí porque es contraintuitivo: `supervivientes`
cuenta **sólo** las células que aportan un fragmento con **apoyo ≥ 2**. Con apoyo 1 todas aportan, y
contarlas daría `supervivientes = consultadas`, una coherencia de **1,0 regalada**. Sería el error de
la ronda 80: una métrica que sube cuando el pool empeora mide redundancia.

## El cuello de cada eje, en una línea

| eje | cuello | qué lo cerraría |
| --- | --- | --- |
| capacidad | el juez ya lee la conclusión; falta re-medir el eje con él | re-medir `eje-capacidad-v82` con el juez corregido |
| cobertura/coste | el tejido paga 3 generaciones para dar 1 respuesta | 3 células más cortas, o composición que suba las resueltas |
| coherencia | no hay mayoría que encontrar en 5 de 7 categorías | bancos con referencias componibles |
| versatilidad | un solo `Specialist` por nicho disponible | hardware |

Ninguno cierra la línea. R82 prohíbe el veredicto `artefacto` para el conjunto.
