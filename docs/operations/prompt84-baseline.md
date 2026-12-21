# Baseline de la ronda 84

- **Ticket**: T1 del prompt 84
- **Reglas**: R11, R55, R103
- **ADR de la doble cifra**: [`0135-capacity-delta-v84.md`](../adr/0135-capacity-at-open-and-close.md) (R103)

## 1 · El estado físico al abrir la ronda

| comprobación | valor |
| --- | --- |
| `HEAD` | `v4.3.2` |
| `git status --porcelain` | vacío |
| `git describe --tags` | `v4.3.2` |
| puerta | **85/85** |
| `compute-capacity.py` | **70,38 %** |
| `check-capacity-delta.py` | **−4,03** contra `v4.3.0` |
| `adr_count` | 126 |
| `docs_count` | 593 |
| ticket-inventory | 151 filas, 0 huérfanos |

## 2 · Las dos cifras de capacidad (R103)

**R103 obliga a publicar dos cifras y a no sustituir una por la otra.**

| cifra | valor | contra qué |
| --- | ---: | --- |
| **capacidad de apertura** | **70,38 %** | la vara vigente (`v4.3.0`) |
| **delta de la ronda** | **0,00** | el estado al abrir |

**Se midió, no se copió.** La cifra se recalculó con `compute-capacity.py` sobre el árbol de `v4.3.2` y
coincide con la publicada; se comprobó porque **una cifra copiada deja de vigilarse**.

**El delta es cero por construcción:** ninguna de las palancas que moverían la capacidad está
implementada. La síntesis de fragmentos queda como `propuesta_con_ADR` (ADR 0131).

## 3 · El cuello que se ataca en esta ronda

| cuello del `v4.3.1` | estado al abrir el `v4.3.2` |
| --- | --- |
| bus sin cablear | **cerrado** — 5 de 5 capas en el camino HTTP |
| juez mide acuerdo | **cerrado** — 100 % de verificación factual, 0 % coseno |
| pool sin diversidad | **cerrado** — `llama-3.2-3b` y `qwen2.5-3b`, nichos distintos |
| agregación elige | **cerrado** — compone en 38,8 % y 30,0 % de las tareas |
| métrica de coherencia artefacto | **cerrado** — `supervivientes / consultadas`, suelo 0 |
| **nuevo: la composición se dispara donde no hace falta** | **abierto** — 14,6 % de las tareas difíciles contra 38,4 % de las fáciles |

**El cuello nuevo tiene cifra y mecanismo**, y está en
[`diagnostico-corroboracion-v84.md`](diagnostico-corroboracion-v84.md).

## 4 · Lo que el enunciado de la ronda declara, y lo que la medición dice

| el enunciado dice | la medición dice |
| --- | --- |
| «la síntesis corrobora el error igual que el acierto» | **`falsado`**: cuando compone acierta el **75 %** (33 de 44) |
| «amplifica la varianza, no la señal» | **`falsado`** como descripción global; cierto en las **6** tareas difíciles donde hubo acuerdo (0 de 6) |
| «la síntesis es factual sólo para números» | **`confirmado`**: `matematicas` 18/18, `depuracion` 0/4, `creatividad` 0 composiciones |
| «el juez sólo verifica números» | **`falsado`**: el juez verifica el **100 %** de las 140 tareas |

## 5 · Presupuesto de la ronda (R55)

| fase | tickets | estimado |
| --- | ---: | ---: |
| Fase 0 · baseline y diagnóstico | 8 | 10,0 h |
| Fase 1 · verificación por tipo | 10 | 16,0 h |
| Fase 2 · ponderación y refutación | 10 | 14,0 h |
| Fase 3 · banco de composición | 10 | 18,0 h |
| Fase 4 · re-medición | 14 | 12,0 h |
| Fase 5 · paper | 4 | 6,0 h |
| Fase 6 · release | 4 | 3,0 h |
| **total** | **60** | **79,0 h** |
