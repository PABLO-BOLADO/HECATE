# Fase 1 — Potencia y genealogía: por qué el efecto no se reproduce

- **Fecha:** 2026-11-06
- **Fase:** 1 (T10–T16)
- **Reglas:** R12, R14, R73, R74
- **Reproducir:** `python scripts/statistical-power.py` · `python scripts/analyze-bank-genealogy.py` ·
  `python scripts/analyze-threshold-sensitivity.py`

## 1 · Los siete tickets

| ticket | estado | artefacto | cifra que lo sostiene |
| --- | --- | --- | --- |
| **T10** potencia de los bancos | `cerrado` | [`banco-v79-potencia.md`](../benchmarks/banco-v79-potencia.md) | 61 da 0,844 a `r=0,1148`; 40 da 0,213 a `r=0,08` |
| **T11** genealogía | `cerrado` | [`genealogia-bancos.md`](../benchmarks/genealogia-bancos.md) | 7 bancos, fuente y fecha de cada uno |
| **T12** sesgo del banco de 61 | `cerrado` | [`sesgo-61-v79.md`](../benchmarks/sesgo-61-v79.md) | **40/40 pares del 40 están en el 61** |
| **T13** análisis del banco de 49 | `cerrado` | [`analisis-49-v79.md`](../benchmarks/analisis-49-v79.md) | única ganadora X-018 por **+0,0129** |
| **T14** cinco hipótesis | `cerrado` | [`hipotesis-no-efecto-v79.md`](../benchmarks/hipotesis-no-efecto-v79.md) | 5 hipótesis con umbral y coste |
| **T15** ataque a las hipótesis | `cerrado` | [`ataque-hipotesis-v79.md`](../benchmarks/ataque-hipotesis-v79.md) | H1 confirmada; H2 falsada como causa; H3 con evidencia |
| **T16** consolidar Fase 1 | `cerrado` | este documento | diagnóstico cerrado |

## 2 · El diagnóstico, en cuatro frases

1. **Los bancos no son independientes.** El de 61 contiene al de 40 entero (40 de 40 pares) y el de 68
   contiene al de 49 salvo un par (48 de 49). **Cero replicaciones independientes hasta esta ronda.**
2. **La potencia no era el problema.** El banco de 61 tenía 0,844 de potencia para la tasa que
   reporta. Observar `≤ 1` acierto en 49 tareas con esa tasa tiene `p = 0,0187`: las dos tasas son
   **estadísticamente incompatibles**, no «una con pocas tareas».
3. **El efecto vive en una ventana de umbral de 0,05.** En el banco ampliado: `p = 0,0078` en 0,600 y
   `0,0156` en 0,625; en 0,550 el tejido ya pierde (`12` contra `11`) y en 0,500 pierde claro
   (`23` contra `27`).
4. **En validación no hay ventana.** A todo umbral por debajo de 0,60 la célula sola gana por goleada:
   `22` contra `9` en 0,500, `11` contra `3` en 0,550, `5` contra `1` en 0,575.

## 3 · Qué queda vivo de cada hipótesis

| hipótesis | estado tras T15 | consecuencia |
| --- | --- | --- |
| **H1** sesgo de construcción | **confirmada** | los bancos existentes no pueden replicar nada |
| **H2** baja potencia | **falsada como causa** | el banco de 61 tenía potencia de sobra |
| **H3** pool sin material compositivo | **evidencia a favor** | P2 pierde 0,0529 contra P1 en las mismas 61 tareas |
| **H4** composición real no medida | **pendiente** | la decide la Fase 2 con bancos ciegos |
| **H5** el juez mide paráfrasis | **bajo sospecha** | efecto en ventana de 0,05; desaparece al cambiar de banco |

## 4 · Lo que la Fase 1 cambia en el plan de la Fase 2

Antes de esta fase, la Fase 2 era «construir dos bancos ciegos y medir». Ahora hay tres exigencias
nuevas, y las tres salen de una cifra:

| exigencia | cifra que la impone |
| --- | --- |
| **la fuente no puede contener nada de `judge-tasks.json`** | contención 100 % de los bancos anteriores |
| **hay que comprobar también la tupla de enteros, no solo el texto** | 7 tareas compartían enteros con el banco viejo sin compartir redacción |
| **hay que medir la sensibilidad al umbral, no un solo umbral** | el efecto existe en 0,600–0,625 y desaparece en 0,550 |

La tercera es la más incómoda: **un banco ciego que solo publique el umbral 0,600 repetiría el error
de construcción anterior con otro nombre.** Por eso la Fase 2 publica la tabla completa de umbrales en
los dos bancos, y la comparación se hace sobre la intersección, no sobre el recuento.

## 5 · Estado al cerrar la fase

| comprobación | resultado |
| --- | --- |
| tickets de la fase | **7 de 7** |
| estados prohibidos | **0** |
| reglas nuevas afectadas | R73 (potencia) y R74 (genealogía) **en verde** |
| reglas pendientes para la Fase 2 | **R72** (hashes, ya en verde) y **R75** (veredicto, exige la medición) |

**El diagnóstico está cerrado. Lo que no está cerrado es el veredicto**, y no puede estarlo: exige una
medición que esta fase no produce. Escribirlo antes de medir sería exactamente el sesgo que la ronda
investiga.
