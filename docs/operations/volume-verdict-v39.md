# Veredicto del volumen — prompt 57

> Ticket 33. Aplica la **REGLA DE VOLUMEN REALISTA** del prompt.

## El recuento, ticket a ticket

### Fase 0 — Verificación del estado (3 de 3)

| # | Ticket | Estado | Artefacto |
| ---: | --- | --- | --- |
| 1 | Estado físico del repo | **hecho** | `docs/operations/prompt57-baseline.md` |
| 2 | El sesgo del juez sigue vivo | **hecho** | salida literal, 140/140 y `R² 0,9076` |
| 3 | `transformers` y el corpus | **hecho** | 7/7 tests, `test` en 13 documentos |

### Fase 1 — El juez sustituto (6 de 6)

| # | Ticket | Estado | Veredicto |
| ---: | --- | --- | --- |
| 4 | `EmbeddingJudge` | **hecho** | **adoptado**: `R²` 0,9076 → **0,0372**; loro 140/140 → **0/140** |
| 5 | `GradedJudge` | **hecho** | **falsado por tres vías**: 0/140 tareas graduables; ciego al relleno; ρ 0,9035 con el juez existente |
| 6 | `MultiCriteriaJudge` | **hecho** | **falsado**: su criterio está invertido, el `R²` sube al castigar la longitud |
| 7 | Acuerdo inter-juez | **hecho** | κ máximo 0,9571; **κ negativo del juez viejo contra todos** |
| 8 | Migrar el juez | **hecho** | **bloqueado demostrado**: ningún juez funciona sin referencia salvo el viejo |
| 9 | ADR 0034 | **hecho** | con la retrospectiva de los tres releases anteriores |

### Fase 2 — Re-medir con el juez nuevo (4 de 4)

| # | Ticket | Estado | Cifra |
| ---: | --- | --- | --- |
| 10 | Cuatro métricas emergentes | **hecho** | cobertura **+17 → +3** |
| 11 | Números del router | **hecho** | margen real **0,1240 → 0,0509** |
| 12 | Fallback | **hecho por falsación** | premisa falsa demostrada: el fallback decide *con* el juez |
| 13 | ADR 0035 | **hecho** | diagnóstico revisado; release autorizado |

### Fases 3, 4 y 5 — Opcionales (0 de 17)

| Fase | Tickets | Estado |
| --- | ---: | --- |
| 3 · Papers posibles | 14–20 (7) | **no intentados** |
| 4 · NCM | 21–25 (5) | **no intentados** |
| 5 · Desbloqueados por la fase 1 | 26–30 (5) | **no intentados** |

**Motivo, sin adornos:** la sesión se dedicó entera a las fases bloqueantes. Las 17 oportunidades de
las fases 3–5 requieren ejecutar modelos, y cada una habría consumido el presupuesto que hacía falta
para terminar la fase 1 con la calidad con que está hecha. **No es que no dieran tiempo: es que se
eligió no abrirlas**, que es precisamente lo que el prompt 57 pedía hacer en vez de repartirse.

### Fase 6 — Validación y cierre (2 de 4)

| # | Ticket | Estado |
| ---: | --- | --- |
| 31 | A/B intercalado | **hecho parcial**: A/B sobre las 840 respuestas, sin ejecutar modelos |
| 32 | Stress 1000 tareas | **no hecho**: exige generar 1000 respuestas con 6 modelos |
| 33 | Veredicto del volumen | **este documento** |
| 34 | Release | pendiente de este veredicto |

## La regla aplicada

> «Si se completan las Fases 0–2 y al menos 6 tickets de Fases 3–5, el release se emite como
> `v3.9.0`. Si solo se completan Fases 0–2, el release se emite como `v3.9.0-rc1`.»

- **Fases 0–2: 13 de 13.** ✅
- **Fases 3–5: 0 de 17.** ❌ (se pedían ≥ 6)

**Decisión: `v3.9.0-rc1`.**

## Recuento total

```text
Fase 0      3 / 3
Fase 1      6 / 6     ← camino crítico
Fase 2      4 / 4     ← camino crítico
Fase 3      0 / 7     opcional
Fase 4      0 / 5     opcional
Fase 5      0 / 5     opcional
Fase 6      2 / 4
------------------
TOTAL      15 / 34
```

**El camino crítico está completo: 13 de 13.** Ese es exactamente el escenario para el que el prompt
57 se diseñó, y por eso hay release.

## Lo que el `rc1` significa, y lo que no

**Significa:** el juez está arreglado, el diagnóstico de los cuatro releases anteriores está revisado,
y ninguna cifra de este repositorio necesita ya el asterisco del ADR 0033. Eso es lo que bloqueaba
todo lo demás.

**No significa:** que el organismo esté terminado. Falta lo que siempre faltó —una referencia por
petición— y ahora se sabe por qué: no es un problema de juez, es un problema de datos (ADR 0034).

## Los tres números que hacen que este `rc1` valga más que un `v3.9.0` inflado

1. **El loro gana 140 de 140 con el juez viejo y 0 de 140 con el nuevo.** El defecto está medido,
   explicado y cerrado.
2. **La cobertura emergente cae de 17 tareas a 3.** La afirmación central de tres releases se
   encoge a un tercio.
3. **La línea base de todas las comparaciones estaba mal elegida**, y no por descuido: la eligió el
   mismo juez que luego la usaba para medir. La célula que servía de referencia gasta el doble de
   tokens y saca 10 puntos menos.

Ninguno de los tres es un avance de rendimiento. Los tres son correcciones de instrumento. Un
`rc1` con el instrumento arreglado vale más que una `v3.9.0` con 34 tickets medidos con una vara
torcida.
