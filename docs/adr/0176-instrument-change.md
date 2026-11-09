# ADR 0176 · Re-medir con otro instrumento no es re-medir una falsación (R138)

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 90
- **Reglas**: R14, R123, R136, R138

## El defecto

R14 dice: **una falsación no se re-mide sin reabrir el ADR**. La regla existe para que una hipótesis
muerta no se resucite cambiando de banco hasta que dé lo que se quería, y es buena.

Pero se ha usado para algo que no dice. Durante cuatro rondas, la prohibición de re-medir ha cubierto
también cosas que **no eran falsaciones, sino mediciones con un instrumento roto**:

| qué | ¿era una falsación? | qué se hizo |
| --- | --- | --- |
| la nota del banco con el juez de embeddings | **no**: el instrumento estaba retirado por R84/R96 | no se re-midió, y siguió alimentando 0,04 de peso |
| el `p50` de 2 859,1 ms de la `v3.6.0` | **no**: son tiempos «NO repetida» con otro pool | no se re-midió, y siguió alimentando 0,06 de peso |
| la composición por pasos (R112) | **sí**: falsada dos veces con tabla | **correcto no re-medirla** |

**Las dos primeras filas no son falsaciones.** Son mediciones cuyo instrumento el propio proyecto
declaró insuficiente. Tratarlas como falsaciones protegidas ha costado 0,10 de peso y 4,74 puntos de
margen durante cuatro rondas.

## La decisión

**R138 · Re-medir con un instrumento distinto es una medición nueva, no una repetición.**

1. Se declara **`instrumento_anterior`** e **`instrumento_nuevo`** en el artefacto.
2. **Las dos cifras se publican juntas** y **no se comparan** como si fueran la misma magnitud (R123).
   Se publica el Δ **del instrumento** aparte del Δ **del sistema**.
3. **R14 sigue vigente para las falsaciones**: la composición por pasos (R112) no se re-mide.

### La frontera, operativa

| situación | ¿se re-mide? | por qué |
| --- | --- | --- |
| la hipótesis se probó con un instrumento **que el proyecto retiró después** | **sí**, y se declaran los dos instrumentos | lo que falló es el instrumento, no la hipótesis |
| la hipótesis se probó con un instrumento **vigente** y falló | **no** (R14) | lo que falló es la hipótesis |
| cambia el banco | **no**, salvo que el ADR lo declare | un número que sube al cambiar de banco no es un número que sube |
| cambia la unidad de medida | **no se compara** (R123) | no es la misma magnitud |

## Cómo se publica

El artefacto nuevo lleva **tres** cifras que no se suman ni se restan entre sí:

| cifra | qué significa |
| --- | --- |
| `nota_con_instrumento_anterior` | lo medido antes, tal cual, **sin retocar** |
| `nota_con_instrumento_nuevo` | lo medido hoy con el vigente |
| `delta_del_instrumento` | la diferencia entre las dos **anteriores**, atribuida al instrumento |

Y **separado**:

| cifra | qué significa |
| --- | --- |
| `delta_del_sistema` | lo que cambió porque el **sistema** cambió, con el instrumento ya fijo |

**Un `delta_del_instrumento` no es una mejora y no cuenta para R38.** Solo cuenta
`delta_del_sistema`. Confundirlos sería lo mismo que contar los +5,54 puntos de definición de la
`v4.0.4`, que ya está escrito en el ADR 0066 como lo que no se hace.

## Verificación

- Todo artefacto nuevo de la fase 2 y 3 lleva `instrumento_anterior` e `instrumento_nuevo`.
- `check-rules.py --solo-instrumento-declarado`.
- **Autoprueba:** un artefacto que solo declara el instrumento nuevo pone el check en rojo.
