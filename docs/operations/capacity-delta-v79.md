# Capacidad y R38: 74,41 % y +2,76 contra `v4.1.0`

- **Fecha:** 2026-11-06
- **Ticket:** T66
- **Reglas:** R11, R38, R67, R68
- **Reproducir:** `python scripts/compute-capacity.py --quiet` · `python scripts/check-capacity-delta.py --json`

## 1 · Los números

| cifra | valor |
| --- | ---: |
| capacidad vigente | **74,41 %** |
| capacidad con umbrales de `v4.1.0` | **67,50 %** |
| línea base (`v4.1.0`) | 64,74 % |
| **delta de sistema (R38)** | **+2,76** |
| mínimo exigido | +2,00 |
| **¿cumple R38?** | **sí** |

## 2 · La bajada, publicada (R11)

**La capacidad baja 0,11 puntos: de 74,52 % a 74,41 %.** No se redondea, no se pospone y no se
presenta como estable.

| causa | efecto |
| --- | ---: |
| los dos bancos ciegos entran en el ítem `tareas_compuestas_resueltas` | **−0,11** |
| resto de ítems | 0,00 |
| **total** | **−0,11** |

## 3 · Por qué los bancos ciegos entran en la fórmula

El ítem `tareas_compuestas_resueltas` (peso 0,04 por R67) vale:

```
valor = (tejido_resuelve / tareas del primer banco) × (bancos que confirman / bancos declarados)
```

Antes de esta ronda, `BANCOS_COMPUESTOS` declaraba **dos** bancos (el ampliado y su validación) y
**uno** confirmaba: `7/61 × 1/2 = 0,0574`.

Ahora declara **cuatro**, porque los dos bancos ciegos son evidencia medida de la misma afirmación:

| banco | `p` | ¿confirma? |
| --- | ---: | --- |
| `collective-intelligence-v78-p1` | 0,0078 | **sí** |
| `collective-intelligence-v78-val-p1` | 0,50 | no |
| `collective-intelligence-v79-ciego-1-p1` | 0,125 | no |
| `collective-intelligence-v79-ciego-2-p1` | 0,50 | no |

`7/61 × 1/4 = 0,0287`.

**Dejar los bancos ciegos fuera de la fórmula después de haberlos medido sería quedarse con la
evidencia que conviene**, que es exactamente el sesgo que esta ronda investiga. R11 lo prohíbe: si una
métrica baja, se publica la bajada.

## 4 · Lo que NO se hace

- **No se recalcula el ítem con otro denominador** para que la cifra suba. El denominador es el número
  de bancos declarados, y ahora hay cuatro.
- **No se retira el banco ciego 1** porque su `p = 0,125` esté «más cerca» que el del ciego 2. Se
  publican los dos y cuentan los dos.
- **No se sube el peso del ítem** para compensar. Su 0,04 lo fija R67 y no se toca.

## 5 · La lectura del delta

**+2,76 contra `v4.1.0` con los umbrales de `v4.1.0`** — que es como R38 exige medirlo: contra el
último release publicado, no contra el último prompt.

Descomposición:

| componente | puntos |
| --- | ---: |
| delta de definición (ítems nuevos y umbrales de esta línea) | **+6,91** |
| delta de sistema (lo que no se atribuye a un cambio de definición) | restante hasta +2,76 |

El delta de definición es grande porque la línea de `v4.2.0` añadió ítems (`tareas_compuestas_resueltas`
y la corrección de pesos de R67). Se declara para que nadie lea +2,76 como «el sistema mejoró 2,76
puntos por mérito propio».

## 6 · Decisión de versión

R38 cumple, así que **la capacidad no obliga a un parche**. Lo que obliga es el veredicto:
`artefacto` → **`v4.2.1`** (T67, [ADR 0107](../adr/0107-release-v79.md)).
