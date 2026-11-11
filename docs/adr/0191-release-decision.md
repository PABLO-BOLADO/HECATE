# ADR 0191 · Decisión de release: `v4.3.9`, y la ronda 91 no puede emitir un minor

- **Fecha:** 2026-11-11
- **Estado:** Aceptado
- **Ronda:** 91
- **Reglas:** R38, R87, R90, R103, R11, R147, R148
- **Relacionado:** [0181](0181-techo-estructural.md) (`superado_por` `techo-v91.md`),
  [0189](0189-cobertura-coste-correction.md), [0190](0190-retired-instruments-charged.md),
  [0159](0159-release-decision.md), [0182](0182-release-decision.md)

## La decisión

> **`v4.3.9`.** Un patch. **R38 no se cumple y no se mueve.**

| criterio | valor | umbral | ¿cumple? |
| --- | ---: | ---: | :---: |
| capacidad al cerrar | **63,46** | — | — |
| Δ sobre la base de R38 (`68,92`) | **−5,46** | **≥ +2,00** | **no** |
| Δ sobre el release anterior (`69,85`) | **−6,39** | — | — |
| Δ sobre la línea base de `v4.1.0` (`64,74`, umbrales base) | **−8,19** | — | — |

$$\Delta = 63{,}46 - 68{,}92 = \mathbf{-5{,}46} \;<\; +2{,}00$$

**No hay ningún minor.** La cifra baja y la bajada se publica (R11). Emitir `v4.4.0` con la cifra
5,46 puntos por debajo de la base sería exactamente lo que R87 prohíbe: un release con la cifra que
conviene en vez de la que hay.

## Por qué baja, y por qué eso es el resultado de la ronda

| corrección | puntos | qué se corrigió |
| --- | ---: | --- |
| `V90-3` · `cobertura_coste` retirado (R144) | **−2,6856** | su curva premiaba consultar menos |
| `V90-1` · `latencia_p50` con la medición nueva (R136) | **−2,1959** | el producto tarda 10 657 ms, no 2 859 |
| `V90-1` · `tokens_por_tarea` con la medición nueva (R136) | **−1,5033** | el producto escribe 62,12 tokens, no 20,20 |
| **total** | **−6,3848** | |

**Las tres son la misma clase de corrección:** el instrumento dejó de mentir. La ronda no perdió
capacidad; **descubrió que la capacidad publicada era 6,39 puntos mayor de lo que ninguna medición
sostenía.** La cifra anterior incluía 0,92 puntos de un eje que premiaba acertar menos y 3,70 de dos
ítems que leían un artefacto de la `v3.9.0` que el propio proyecto había declarado retirado.

## Las siete predicciones, contrastadas

| # | predicción | resultado | veredicto |
| --- | --- | --- | --- |
| **P1** | los tokens bajan de 20,21 a **≤ 14** | **10,25** (−83,5 % sobre el producto real de 62,12) | **cumple** |
| **P2** | la nota no baja más de 0,02 (≥ 0,5065) | **0,4592** | **falsada** |
| **P3** | `latencia_p50` ≥ 0,55 con el protocolo de R142 | **0,1342** | **falsada** |
| **P4** | la curva de `cobertura_coste` es invertida | estado 0,860460 (k=1) → 0,174266 (k=6) con resueltas 37 → 45 | **cumple** |
| **P5** | la honestidad cuesta **−1,07 ± 0,30** | **−3,6992** por los dos ítems, más −2,6856 del eje | **falsada** |
| **P6** | la capacidad final es **≥ +2,00** sobre 68,92 | **−5,46** | **falsada** |
| **P7** | el traspaso repite 0 fases y salta 0 | 0 repetidos / 0 saltados | **cumple** |

**Tres cumplidas, cuatro falsadas.** Las cuatro falsadas se publican con su tabla, no con prosa (R108).

## Lo que la ronda encontró y no estaba en el enunciado

1. **La premisa de la ronda era falsa.** El prompt suponía que el producto emite 20,21 tokens y que el
   instrumento medía 4,54× más trabajo. Medido: **el producto emite 62,12 tokens** — el 20,21 venía de
   `measure-emergence.py:204`, que **sí** manda la instrucción de brevedad; el producto no manda
   ninguna. No era un instrumento midiendo otro trabajo: era el producto escribiendo de más porque
   nadie le pedía brevedad.
2. **El juez de la fase 2 puntuaba con el banco a medias.** Leía los `keywords` de un volcado que no
   los lleva, y `ref.get("keywords") or []` convertía el campo ausente en lista vacía **sin fallar**.
   Eso invirtió el signo de la corrección: la fase 2 publicó +0,0179 y la cifra buena es **−0,0596**.
3. **El medidor de la inversión casi esconde la inversión.** El pool declara 7 celdas y solo 6
   responden; la fila `k = 7` repetía la de `k = 6`, rompía la monotonía estricta y escribía
   `invertido: false`. El eje se quedaba dentro por un artefacto del tamaño declarado del pool.
4. **R136 estaba verde, y ese era el problema.** Comprueba que la excepción esté en un ADR, no que la
   prohibición se cumpla; su condición de fallo murió el día que alguien documentó el incumplimiento.

## Qué **no** se movió, y se dice

| | valor | por qué no se movió |
| --- | ---: | --- |
| `capacidad_solo_tejido` | 0,3750 | con respuestas cortas da 1,0000 pero `p = 0,125`: **no medible** (R126) |
| `tareas_compuestas_resueltas` | 0,028689 | sus 244 generaciones están declaradas y no ejecutadas (`V90-4`) |
| `nodos_fisicos` | 0,3333 | 1 de 3 nodos; es dinero, no software |
| `versatilidad` | 0,2000 | sin cambios de banco |
| `coherencia` | 0,0000 · retirada | su control sigue dando `efecto real (negativo)` |
| R38 | **+2,00** | **un umbral no se mueve para que un release quepa** |
| condición A del hardware | 2 de 4 | se **alejó**: de 17,06 a 23,45 puntos |

## La deuda que la ronda deja nombrada, con su precio

El margen más grande y más barato del tablero son **7,47 puntos** en `latencia_p50` +
`tokens_por_tarea`, y se pagan **enviando la instrucción de brevedad desde
`crates/core/hecate-node/src/ingress.rs`**. La fase 3 midió que lleva la respuesta de 47,26 a 10,25
tokens con el **98 %** de cumplimiento, y que cuesta **−2,03** de nota: neto **+4,115**.

**No se cobra en esta ronda** porque R8 exige que el ticket cambie la respuesta del binario, y el
binario no la ha cambiado. Es la lección del prompt 62: *el bar está en el código, no en los
documentos*. La ronda que lo active y lo mida cobra 4,115 puntos; con ellos la cifra quedaría en
**67,58**, todavía por debajo de la base de R38.

## Consecuencias

- **`v4.3.9`**, patch. `Cargo.toml`, `pyproject.toml` y `CITATION.cff` en el mismo commit.
- **El techo se recalcula** ([`techo-v91.md`](../operations/techo-v91.md)): +7,72, hacia arriba, porque
  el suelo bajó.
- **El hardware se re-decide** ([`hardware-decision-v91.md`](../operations/hardware-decision-v91.md)):
  **esperar**, y a 23,45 puntos en vez de 17,06.
- **La próxima ronda hereda una palanca de 7,47 puntos con el precio medido** y una línea de código
  pendiente.

## Verificación

```bash
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
.venv/Scripts/python.exe scripts/compute-capacity.py | tail -1
bash scripts/tag-release.sh
```
