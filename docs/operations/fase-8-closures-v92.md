# Fase 8 · cierre · los ejes, la capacidad y el tablero

> **Ronda 92** · tickets **T69–T76** · 8 tickets · **0 generaciones** (todo leído del árbol)
> Capacidad **68,23** · R38 pide **+2,00 sobre 68,92** → **no cumple**

| ticket | estado | artefacto | qué deja |
| --- | --- | --- | --- |
| **T69** | cerrado | docs/benchmarks/manifestacion-v92.md | los cuatro ejes con su cifra viva y por qué no los mueve el contrato (§2) |
| **T70** | cerrado | docs/benchmarks/manifestacion-v92.md | los controles negativos, citados y no rehechos, con su motivo (R14) |
| **T71** | cerrado | docs/benchmarks/manifestacion-v92.md | `cobertura_coste` **no vuelve**: la inversión no la arregla la brevedad (§5) |
| **T72** | cerrado | docs/operations/fase-8-closures-v92.md | **P6 falsada**: 68,23 < 70,92 (§1) |
| **T73** | cerrado | docs/operations/tablero-v92.md | el tablero: los cinco mayores márgenes están todos bloqueados |
| **T74** | cerrado | examples/palancas-v92.json | la palanca cobrada con sus 4,774 y su test |
| **T75** | cerrado | docs/operations/ticket-audit.md | **0 huérfanos** y **8 abiertos con dueño** de 15 |
| **T76** | cerrado | docs/operations/fase-8-closures-v92.md | esta acta |

## 1 · T72 · P6, falsada

> *Predicción:* la capacidad final es **≥ +2,00** sobre 68,92, es decir **≥ 70,92**.
> *Falsación:* `< 70,92` → `v4.3.10` y el techo se actualiza.

**Medido: 68,23.** Falsada por **2,69 puntos**. Y por **0,69** ni siquiera se recupera la base
68,92 de la que partió la ronda 91.

No es un fracaso del trabajo: la divergencia está cerrada y probada con un test de extremo a extremo.
Es que **la palanca valía 4,77 y no 8,58**, porque tres ítems —`calidad_del_banco`,
`acierto_del_banco` y `throughput`— **restan 1,27 puntos** al acortar las respuestas.

## 2 · Los cuatro ejes, y el hallazgo de `versatilidad`

| eje | estado | peso | aporta | ¿entra? |
| --- | ---: | ---: | ---: | :---: |
| capacidad (`capacidad_solo_tejido`) | 0,375000 | 0,06 | 2,2500 | **sí** |
| cobertura/coste | 0,671403 | 0,04 | 0,0000 | **no** (R144) |
| coherencia | 0,375000 | 0,03 | 0,0000 | **no** (R121) |
| versatilidad | **0,000000** | 0,02 | 0,0000 | sí |

**Suma 2,25 de 68,23.** Dos de los cuatro están fuera de la fórmula y el peso no se redistribuye.

**Hallazgo: `versatilidad` tenía tres artefactos y ninguno declaraba `superado_por`.** `v87` y `v88`
dicen 0,0000, `v89` dice **0,2000**, y la fórmula lee `v87`. Es una violación de R123 y se resolvió
**sin subir la cifra**:

- `v87` sigue siendo la canónica (**0,0000**).
- `v88` queda marcado `superado_por: eje-versatilidad-v89.json`.
- `v89` queda marcado **`no_adoptado`** con su motivo y su precio: adoptarlo valdría **+0,40**, que
  llevaría la capacidad a 68,63 — **todavía por debajo de 68,92**. No cambia ninguna decisión.

**Y el motivo es la lección del propio repositorio:** la ronda 89 pasó de 0,0000 a 0,2000 **cambiando
de banco**, y *un número que sube al cambiar de banco no es un número que sube*.

## 3 · T71 · `cobertura_coste` no vuelve

Su retirada (R144, ADR 0189) no fue por la longitud de la respuesta: fue porque la curva era
**estrictamente decreciente en `k`** mientras las resueltas subían — premiaba consultar menos.
**Acortar las respuestas mueve numerador y denominador en la misma dirección**, así que el contrato no
arregla la inversión. Reabrirlo exige re-medir su banco con el contrato nuevo, y esas generaciones no
están en el presupuesto de la ronda.

Queda retirado, con su margen de **4,0000** publicado para que se vea lo que costaría hacerlo bien.

## 4 · T73 · El tablero, y la frase que importa

**Los cinco mayores márgenes de la fórmula están todos bloqueados, cada uno por una regla distinta:**

| ítem | margen | bloqueo |
| --- | ---: | --- |
| `cobertura_coste` | 4,0000 | instrumento invertido (R144) |
| `tareas_compuestas_resueltas` | 3,8852 | **presupuesto** (244 generaciones) |
| `capacidad_solo_tejido` | 3,7500 | **potencia** (`n = 8`, `p = 0,7266`) |
| `nodos_fisicos` | 3,3333 | **hardware** |
| `coherencia` | 3,0000 | `entra_en_la_formula: false` (R121) |

**Y `latencia_p50` se ha saturado**: 1,0000 es el techo de la fórmula, así que el ítem de más peso de
los seis deja de ser una palanca.

El único que no está bloqueado por hardware **es el de 3,885 puntos**, y es el candidato nombrado
para la ronda 93.

## 5 · T75 · El backlog

`audit-tickets.py`: **155 tickets auditados, 0 huérfanos**, 8 abiertos con dueño y fecha de 15 (R25,
R26). Los 8 son los mismos cuatro de hardware y los cuatro de software que ya venían abiertos: **la
ronda 92 no abre ninguno nuevo**, porque todas sus deudas quedan cerradas con cifra o declaradas en
esta acta.

## 6 · Verificación

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet      # CAPACIDAD: 68.23
.venv/Scripts/python.exe scripts/build-capacity-contratos-v92.py  # el reparto por contrato
.venv/Scripts/python.exe scripts/audit-tickets.py                 # 0 huérfanos, 8 abiertos
python scripts/check-fase.py 8 && python scripts/check-constancia.py
```
