# Prompt 69 · T1 — Inventario de los tickets de los prompts 64 a 68

> **Este documento no sale de la memoria de la sesión.** Los títulos se extraen de los cinco
> mensajes de usuario que contienen los prompts 64, 65, 66, 67 y 68; el estado de cada fila se
> comprueba con `git grep`, `Test-Path` o el commit que lo cerró, y la evidencia va en la última
> columna. Lo que no se pudo comprobar se dice.

## 1 · La aritmética del enunciado no cuadra, y no por poco

El prompt 69 abre con una tabla y una cifra: **158 tickets, 40 cerrados, 118 abiertos**.

| fila | lo que dice el enunciado | lo que hay |
| --- | ---: | ---: |
| P64 | 32 | **32** |
| P65 | 16 | **16** |
| P66 | 10 | **10** |
| P67 | 31 | **31** |
| P68 | 32 | **32** |
| P69 | 37 | 37 (propuestos, ninguno ejecutado) |
| **suma** | **158** | **158** |

La suma de la columna es correcta, y por eso el error es fácil de no ver: **158 incluye los 37
tickets que el propio prompt 69 propone**. Al restarles los 40 cerrados, los 37 se cuentan como
deuda heredada **y** como trabajo de este prompt. Los tickets realmente heredados son
`158 − 37 = 121`.

La segunda cifra tampoco se sostiene. La tabla de §3, hecha contando fila a fila, da **71 resueltos**
(63 cerrados con evidencia y 8 falsados con su número) y **19 abiertos** (9 abiertos y 10 bloqueados),
no 40 cerrados y 118 abiertos. La razón de la diferencia es la misma de siempre: **nadie llevaba la
cuenta**, así que el resumen se escribía de memoria y salía corto en cierres y largo en deuda.

No es una errata sin consecuencias: es la diferencia entre «cerrar 103» —imposible— y cerrar **31 con
ADR**, dejar **20 filas abiertas que son once trabajos** y resolver el resto con la evidencia que ya
existe.

### 1.1 La segunda corrección: los números de ticket del prompt no apuntan a lo que dice

El prompt describe cada ticket con una referencia a su prompt de origen, y **siete de las diez
referencias son falsas** (comprobadas contra los títulos extraídos):

| el prompt 69 dice | el ticket real es |
| --- | --- |
| `CascadaLazy` (P64 T7, P65 T24) | P64 T7 es *Conformal Cascade*; P65 **no tiene T24**; el real es **P68 T24** |
| `CascadaProbabilistica` (P64 T10) | P64 T10 es *R2-Pareto-Cascade*; el real es **P67 T10** |
| `VerificationCache` (P67 T23) | P67 T23 es *Plan de adquisición*; el real es **P67 T8** y **P68 T23** |
| `EarlyExitConfianza` (P64 T6, P65 T26) | P64 T6 es *matriz de prioridad*; P65 **no tiene T26**; el real es **P64 T12 / P67 T11** |
| `ParetoPolicy` (P64 T15) | P64 T15 es *KVTC*; el real es **P64 T10** |
| `Speculative-NCM` (P64 T24) | P64 T24 es *test plan de placas*; el real es **P64 T17** |
| `ODAR-TS` (P65 T3) | **correcto** |

Por eso el inventario no se construye con las referencias del prompt: se construye con los
títulos de los prompts originales. Un backlog que se copia de su propio resumen deriva; uno que
se recalcula desde la fuente no.

## 2 · La tabla completa (121 filas)

`trabajo` marca el **trabajo único** detrás de la fila. Los prompts 67 y 68 volvieron a abrir
los mismos trabajos con otro número: `B1`…`B5` son la vía B y `C1`…`C6` la vía C. Una fila con
`-` no tiene trabajo pendiente.

| id | título | estado | código | test | trabajo | evidencia |
| --- | --- | --- | :-: | :-: | :-: | --- |
| `P64-01` | Eje routing y cascadas — papers 2025–2026 | **cerrado** | no | no | - | `docs/research/14-deep-research-2027-Q1.md` (commit `510bddf`) |
| `P64-02` | Eje KV cache y eficiencia de inferencia | **cerrado** | no | no | - | §KV cache de `14-deep-research-2027-Q1.md` |
| `P64-03` | Eje decodificación especulativa y early exit | **cerrado** | no | no | - | §decodificación especulativa de `14-deep-research-2027-Q1.md` |
| `P64-04` | Eje heterogéneo y edge | **cerrado** | no | no | - | §heterogéneo de `14-deep-research-2027-Q1.md` |
| `P64-05` | Eje evaluación y jueces | **cerrado** | no | no | - | §evaluación y jueces de `14-deep-research-2027-Q1.md` |
| `P64-06` | Matriz de prioridad y plan de hibridación | **cerrado** | no | no | - | `docs/research/15-priority-matrix-2027-Q1.md` |
| `P64-07` | Conformal Cascade (`arXiv:2607.25018`) en `repartir_en_cascada` | **cerrado** | sí | sí | - | `conformal_cascade.rs`, `--cascade-conformal`, `metrica_28` |
| `P64-08` | Conformal Alignment edge-cloud (`arXiv:2510.17543`) | **eliminado** | no | no | - | 0 coincidencias de `conformal_alignment` — ADR 0049 |
| `P64-09` | ODAR-TS (`ArcAsha`) activado en `ingress` | **cerrado** | sí | sí | - | `--routing-policy thompson`, `docs/benchmarks/odar-ts-v39.md` |
| `P64-10` | R2-Pareto-Cascade | **eliminado** | no | no | - | 0 coincidencias de una política Pareto — ADR 0049 |
| `P64-11` | Routing por dificultad + longitud (HyDRA-FLARE) | **falsado** | sí | sí | - | `perplejidad_ncm` medida: **AUC 0,4991** = azar |
| `P64-12` | Early exit (T-Tamer/SimExit/LYNX) en `repartir_en_cascada` | **eliminado** | no | no | - | 0 coincidencias de early exit — ADR 0049 |
| `P64-13` | Medir el organismo vs la mejor célula con routing nuevo | **cerrado** | sí | sí | - | `metrica_27_tesis` (constante/ODAR/utility/oráculo) |
| `P64-14` | GAAC (`arXiv:2610.38210`) en el sidecar | **eliminado** | no | no | - | GAAC: 0 coincidencias en código — ADR 0048 |
| `P64-15` | KVTC (`arXiv:2511.01815`) para contexto largo | **eliminado** | no | no | - | KVTC: 0 coincidencias en código — ADR 0048 |
| `P64-16` | EASD (`arXiv:2512.23765`) con `smollm2-360m` | **eliminado** | no | no | - | EASD: 0 coincidencias en código — ADR 0048 |
| `P64-17` | Speculative-NCM con EASD | **eliminado** | no | no | - | `speculative.rs` existe, pero sin borrador NCM — ADR 0048 |
| `P64-18` | ThinKV (`arXiv:2510.01290`) para reasoning | **eliminado** | no | no | - | ThinKV: 0 coincidencias en código — ADR 0048 |
| `P64-19` | Medir latencia y coste con KV nuevo | **eliminado** | no | no | - | depende de T14–T18, que no existen — ADR 0048 |
| `P64-20` | HeteroMosaic (`arXiv:2607.12839`) en el emulador | **eliminado** | no | no | - | HeteroMosaic: 0 coincidencias — ADR 0048 |
| `P64-21` | DySCo (`arXiv:2610.08268`) edge-cloud | **eliminado** | no | no | - | DySCo: 0 coincidencias — ADR 0048 |
| `P64-22` | Compilar ARM64 en la placa (o QEMU) | **bloqueado** | no | no | C1 | `ring` exige `aarch64-linux-gnu-gcc` — ADR 0046 |
| `P64-23` | Docker lab real (o alternativa documentada) | **bloqueado** | sí | sí | C5 | `scripts/check_docker_lab.py` es estático: no hay Docker — ADR 0051 |
| `P64-24` | Test plan para Jetson + Radxa + ThinkPad | **cerrado** | no | no | - | `docs/operations/deploy-radxa-jetson.md`, `two-machines-final.md` |
| `P64-25` | Medir el organismo en el emulador heterogéneo | **eliminado** | no | no | - | `mesh-net-emulator` no es hardware (Regla 15) — ADR 0051 |
| `P64-26` | Activar las 9 capacidades validadas | **falsado** | sí | sí | - | 4 enviadas, **1 activa** (P61); 9 validadas no existían |
| `P64-27` | A/B intercalado de todo lo activo | **cerrado** | sí | sí | - | `metrica_21` y `metrica_27`: A/B intercalado en la misma sesión |
| `P64-28` | Stress test 1000 tareas con todo activo | **cerrado** | sí | sí | - | `docs/benchmarks/stress-1000.md` (commit `b3ba94e`) |
| `P64-29` | Cuatro métricas emergentes v6 con todo activo | **cerrado** | sí | sí | - | `four_metrics.rs` + ADR 0027 |
| `P64-30` | ADR 0041 — Decisión final | **cerrado** | no | no | - | absorbido: la decisión vive en ADR 0042 y 0043; el número 0041 no se usó |
| `P64-31` | Actualizar `real-progress.md` y `vision.md` | **cerrado** | no | no | - | `c3e0198` (37,56 %) y `docs/vision.md` (`b1a5d88`) |
| `P64-32` | Release `v3.10.0` (o `v3.9.1`) | **falsado** | no | no | - | `v3.10.0` no se emitió: salió `v3.9.0-rc1` → `v3.9.0` |
| `P65-01` | Confirmar verify.sh y árbol limpio | **cerrado** | no | no | - | `docs/operations/prompt65-baseline.md` |
| `P65-02` | Conformal Alignment (`arXiv:2510.17543`) — traducción declarada | **eliminado** | no | no | - | 0 coincidencias — ADR 0049 |
| `P65-03` | ODAR-TS — el ticket clave (mayor ROI de toda la Fase 1) | **cerrado** | sí | sí | - | 26 tests, `--routing-policy`, `odar-ts-v39.md` |
| `P65-04` | R2-Pareto-Cascade — verificar y decidir | **eliminado** | no | no | - | 0 coincidencias — ADR 0049 |
| `P65-05` | HyDRA-FLARE — features de longitud y perplejidad | **falsado** | sí | sí | - | perplejidad como feature: **AUC 0,4991** |
| `P65-06` | Early exit — verificar existencia | **eliminado** | no | no | - | 0 coincidencias — ADR 0049 |
| `P65-07` | Medir organismo vs célula (gate del release) | **cerrado** | sí | sí | - | `metrica_27_tesis` |
| `P65-08` | Papers de KV cache (2023-2025) | **cerrado** | no | no | - | `docs/research/17-kv-cache-2024-2025.md` |
| `P65-09` | Papers de routing (2024-2025) | **cerrado** | no | no | - | `docs/research/16-deep-research-2024-2025.md` |
| `P65-10` | Papers de heterogéneo (2024-2025) | **cerrado** | no | no | - | `docs/research/18-heterogeneous-2024-2025.md` |
| `P65-11` | Papers de cascadas (2023-2025) | **cerrado** | no | no | - | `docs/research/19-cascades-2023-2025.md` |
| `P65-12` | Matriz consolidada + 5 papers seleccionados | **cerrado** | no | no | - | `docs/research/20-papers-master-index.md` |
| `P65-13` | El paper con mayor ROI de Fase 2 | **falsado** | sí | sí | - | híbrido #1: `hybrid-1-v39.md`, **falsado sin trade-off** |
| `P65-14` | El paper #2 de Fase 2 | **cerrado** | sí | sí | - | híbrido #2: `hybrid-2-v39.md`, **0,6009 a fracción 0,50** |
| `P65-15` | El paper #3 (si hay tiempo) | **eliminado** | no | no | - | el tercer paper nunca se eligió — ADR 0048 |
| `P65-16` | Veredicto y release | **cerrado** | no | no | - | `v3.9.0-rc1` (`fab6014`) |
| `P66-01` | Confirmar y arreglar el estado tras Prompt 65 | **cerrado** | no | no | - | `docs/operations/prompt66-baseline.md` |
| `P66-02` | Estado de los 8 tickets de P65 que quedaron abiertos | **cerrado** | no | no | - | `docs/operations/prompt66-p65-gaps.md` — auditoría ticket a ticket |
| `P66-03` | KV cache 2024-2025 (5 papers verificados) | **cerrado** | no | no | - | `docs/research/17-kv-cache-2024-2025.md` |
| `P66-04` | Heterogéneo 2024-2025 (5 papers verificados) | **cerrado** | no | no | - | `docs/research/18-heterogeneous-2024-2025.md` |
| `P66-05` | Cascadas 2023-2025 (5 papers verificados) | **cerrado** | no | no | - | `docs/research/19-cascades-2023-2025.md` |
| `P66-06` | Híbrido #1 — el de mayor ROI de la matriz | **falsado** | sí | sí | - | `hybrid-1-v39.md`: la banda contiene 5 de 6; `qwen2.5-3b` gana en μ **y** tokens |
| `P66-07` | Híbrido #2 — el de segundo mayor ROI | **cerrado** | sí | sí | - | `hybrid-2-v39.md`: matizado, paga tokens por construcción |
| `P66-08` | La medición de la tesis — el único ticket que importa | **cerrado** | sí | sí | - | `thesis-v39.md` + `metrica_27_tesis`: la tesis **se falsa** |
| `P66-09` | Actualizar `real-progress.md` y ADR con la conclusión | **cerrado** | no | no | - | ADR 0042 y progreso 37,56 → **37,06** |
| `P66-10` | Release con la cifra | **cerrado** | no | no | - | `v3.9.0-rc2` (`bca1aab`) → `v3.9.0` (`942973d`) |
| `P67-01` | Confirmar el estado físico y los cuatro números | **cerrado** | no | no | - | `docs/operations/prompt67-baseline.md` |
| `P67-02` | ADR 0043 — Aceptar la falsación, cerrar la línea de routing | **cerrado** | no | no | - | ADR 0043 — la línea de routing se cierra |
| `P67-03` | Las tres vías abiertas — documento de estrategia | **cerrado** | no | no | - | `docs/architecture/v4-strategy.md` |
| `P67-04` | Marcar los papers ya implementados vs los que quedan por aplicar | **cerrado** | no | no | - | `docs/research/20-papers-master-index.md` (§aplicados/aplicables/cerrados) |
| `P67-05` | Revisar `metrica_27` y sus tres testigos | **cerrado** | no | no | - | `docs/operations/prompt67-t5-metrica.md` |
| `P67-06` | Estimar el esfuerzo total del prompt 67 | **cerrado** | no | no | - | `docs/operations/prompt67-plan.md` |
| `P67-07` | `CascadaPerezosa` — verificar solo cuando la confianza es baja | **eliminado** | no | no | — | 0 coincidencias de `CascadaPerezosa` — ADR 0049 |
| `P67-08` | Cache de verificaciones por tarea | **eliminado** | no | no | - | 0 coincidencias de cache de verificaciones — ADR 0049 |
| `P67-09` | Batching de verificaciones | **eliminado** | no | no | - | 0 coincidencias de batching de verificaciones — ADR 0049 |
| `P67-10` | Verificación probabilística (muestreo) | **eliminado** | no | no | - | 0 coincidencias de verificación por muestreo — ADR 0049 |
| `P67-11` | Early exit por confianza calibrada | **eliminado** | no | no | - | 0 coincidencias — ADR 0049 |
| `P67-12` | Speculative decoding con EASD | **eliminado** | no | no | - | EASD: 0 coincidencias — ADR 0048 |
| `P67-13` | Medir vía A completa — ¿se alcanza el objetivo? | **cerrado** | sí | sí | - | `metrica_29`: frontera **monótona**, mínimo 21,5 tokens |
| `P67-14` | Docker lab real (o bloqueo documentado) | **bloqueado** | sí | sí | C5 | = P64-23 — ADR 0051 |
| `P67-15` | Prefill en un nodo, decode en otro (DistServe/Splitwise) | **abierto** | sí | no | B1 | `Splitwise` está en `partition.rs`; falta el reparto prefill/decode |
| `P67-16` | Distribuir el batch entre dos nodos | **abierto** | no | no | B2 | = P68-09 |
| `P67-17` | Pipeline paralelo (prefill y decode simultáneos) | **abierto** | no | no | B3 | = P68-10 |
| `P67-18` | Medir vía B completa | **abierto** | no | no | B4 | = P68-11 con inferencia real (Regla 22) |
| `P67-19` | Considerar si la vía B justifica hardware | **abierto** | no | no | B5 | depende de B4; hoy solo hay mock |
| `P67-20` | Compilar ARM64 en Jetson (o QEMU) | **bloqueado** | no | no | C1 | = P64-22 — ADR 0046 |
| `P67-21` | Test plan Jetson Orin Nano | **cerrado** | no | no | - | `docs/operations/deploy-radxa-jetson.md` |
| `P67-22` | Test plan Radxa Cubie A7Z | **cerrado** | no | no | - | `docs/operations/deploy-radxa-jetson.md` |
| `P67-23` | Plan de adquisición y desbloqueo | **cerrado** | no | no | - | `docs/operations/hardware-acquisition-v40.md` |
| `P67-24` | Perfil de Jetson en placa (si hay acceso) | **bloqueado** | no | no | C3 | perfil en placa: no hay placa — ADR 0046 |
| `P67-25` | Medir vía C completa | **bloqueado** | no | no | C4 | = P68-20 — ADR 0046 |
| `P67-26` | KV cache — aplicar el paper #1 de la ronda de P66 | **eliminado** | no | no | - | paper de KV cache nunca aplicado — ADR 0048 |
| `P67-27` | Heterogéneo — aplicar el paper #1 de P66 | **eliminado** | no | no | - | paper de heterogéneo nunca aplicado — ADR 0048 |
| `P67-28` | Speculative decoding mejorado | **eliminado** | no | no | - | 0 coincidencias — ADR 0048 |
| `P67-29` | A/B intercalado de todas las capacidades nuevas | **cerrado** | sí | sí | - | `metrica_21`/`metrica_27` intercaladas |
| `P67-30` | Veredicto del objetivo — ¿se cumple alguna vía? | **cerrado** | no | no | - | `docs/operations/route-verdict-v40.md` |
| `P67-31` | Release (`v4.0.0` o `v3.9.0`) | **cerrado** | no | no | - | `v3.9.0` (`942973d`) |
| `P68-01` | Confirmar el estado físico y los cuatro números | **cerrado** | no | no | - | `docs/operations/prompt68-baseline.md` |
| `P68-02` | ADR 0044 — Plan de desbloqueo de las tres vías | **cerrado** | no | no | - | ADR 0044 |
| `P68-03` | Plan detallado de vía B — los 7 tickets concretos | **cerrado** | no | no | - | `docs/benchmarks/route-b-v40.md`, `route-b-local.md` |
| `P68-04` | Plan detallado de vía C — los 7 tickets concretos | **cerrado** | no | no | - | `docs/operations/hardware-blocked-v40.md` |
| `P68-05` | Plan detallado de vía A — los 6 tickets concretos | **cerrado** | no | no | - | `docs/benchmarks/route-a-v40.md` |
| `P68-06` | Estimar el esfuerzo total del prompt 68 | **cerrado** | no | no | - | `prompt68-baseline.md` §esfuerzo |
| `P68-07` | `--listen` distintos, dos `hecate-node serve` | **cerrado** | sí | sí | - | `69dca2f`: dos `hecate-node serve`, **11 comprobaciones, 0 fallos** |
| `P68-08` | `--partition prefill-decode` (Splitwise ya existe, ADR 0003) | **abierto** | sí | no | B1 | = P67-15 |
| `P68-09` | Distribuir el batch (round-robin) | **abierto** | no | no | B2 | round-robin entre dos nodos |
| `P68-10` | Pipeline paralelo (prefill i+1 + decode i) | **abierto** | no | no | B3 | prefill i+1 con decode i |
| `P68-11` | Medir vía B con dos procesos locales | **cerrado** | sí | sí | - | **parcial** (Regla 22): +0,5 ms p50 / +19,9 ms p95, sin inferencia |
| `P68-12` | ¿Justifica la vía B comprar placas? | **cerrado** | no | no | - | `hardware-acquisition-v40.md`: no se compra con mock |
| `P68-13` | Considerar `mesh-net-emulator` como validación (no como hardware) | **eliminado** | no | no | - | `mesh-net-emulator` no sustituye hardware (Regla 15) — ADR 0051 |
| `P68-14` | `ring` en aarch64 — intentar cross-compile con `gcc-aarch64-linux-gnu` | **bloqueado** | no | no | C1 | medido en P68: `ring` pide `aarch64-linux-gnu-gcc` — ADR 0046 |
| `P68-15` | `ring` en aarch64 — ruta QEMU nativo | **bloqueado** | no | no | C2 | QEMU: no hay distro WSL ni `qemu-aarch64` — ADR 0046 |
| `P68-16` | `ring` en aarch64 — ruta compilación en placa | **bloqueado** | no | no | C3 | compilar en placa: no hay placa — ADR 0046 |
| `P68-17` | Sustituir `ring` por `rustls` (si es viable) | **abierto** | no | no | C6 | sustituir `ring` por `rustls`: coste M, riesgo alto (ADR 0046) |
| `P68-18` | Test plan Jetson Orin Nano (actualizado) | **cerrado** | no | no | - | `deploy-radxa-jetson.md` |
| `P68-19` | Test plan Radxa Cubie A7Z | **cerrado** | no | no | - | `deploy-radxa-jetson.md` |
| `P68-20` | Medir vía C | **bloqueado** | no | no | C4 | medir vía C: sin placa no hay `uname -a` — ADR 0046 |
| `P68-21` | `coste_de_la_cascada` — contabilidad incremental | **falsado** | sí | no | - | el criterio compara un incremento con un total: cumple hasta en 21,5 |
| `P68-22` | `CascadaDiff` — verificar solo donde la constante fallaría | **eliminado** | no | no | - | 0 coincidencias de `CascadaDiff` — ADR 0049 |
| `P68-23` | `CascadaCache` — cachear verificaciones por embedding | **eliminado** | no | no | - | 0 coincidencias de `CascadaCache` — ADR 0049 |
| `P68-24` | `CascadaLazy` — verificar solo cuando la confianza es baja | **eliminado** | no | no | - | 0 coincidencias de `CascadaLazy` — ADR 0049 |
| `P68-25` | Nueva señal — hidden state del prefill | **falsado** | sí | sí | - | **AUC 0,7563** (IC95 0,6605–0,8449) < 0,80 — ADR 0047 |
| `P68-26` | Medir vía A completa | **cerrado** | sí | sí | - | `metrica_29`: vía A cerrada por frontera monótona |
| `P68-27` | Paper #1 de KV cache (Fase 2 de P67, nunca aplicado) | **eliminado** | no | no | - | paper de KV cache — ADR 0048 |
| `P68-28` | Paper #1 de heterogéneo (Fase 2 de P67) | **eliminado** | no | no | - | paper de heterogéneo — ADR 0048 |
| `P68-29` | A/B intercalado de todo lo activado | **cerrado** | sí | sí | - | A/B intercalado ya vigente |
| `P68-30` | Veredicto del objetivo | **cerrado** | no | no | - | `route-verdict-v40.md` |
| `P68-31` | ADR 0045 — Decisión final | **cerrado** | no | no | - | ADR 0045 — la política de backlog (Reglas 25–28) |
| `P68-32` | Release (`v4.0.0` o `v3.9.1`) | **cerrado** | no | no | - | `v3.9.1` (`4286a45`) |

## 3 · El recuento, con la cuenta hecha por el programa que generó la tabla

| estado | filas | qué significa |
| --- | ---: | --- |
| **cerrado** | 63 | el artefacto existe y se puede señalar con una ruta o un commit |
| **falsado** | 8 | se midió y la hipótesis no se cumplió; la cifra está publicada |
| **eliminado** | 31 | no existe y no se va a construir; cada uno con su ADR |
| **bloqueado** | 10 | requiere hardware o toolchain que esta máquina no tiene |
| **abierto** | 9 | trabajo real pendiente |
| pendiente | 0 | se resolvió en este prompt (T13) |
| **total** | **121** | |

De esas 19 filas abiertas o bloqueadas salen **11 trabajos únicos**: `B1`, `B2`, `B3`, `B4`, `B5`, `C1`, `C2`, `C3`, `C4`, `C5`, `C6`.
Esa es la deuda real. El resto son ítems cerrados, falsados o eliminados, o el mismo trabajo
contado dos y tres veces.
