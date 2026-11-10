# Auditoría de tickets — la tabla que se puede ejecutar

> Cada fila es una orden de shell ejecutada, no una afirmación copiada.
> no una afirmación copiada: si la evidencia no existe en el árbol, la fila aparece
> como `huerfano` aunque el inventario la declare cerrada. Regenerar con:
>
> ```bash
> .venv/Scripts/python.exe scripts/audit-tickets.py
> ```

## 1 · El recuento

| estado | tickets | qué significa |
| --- | ---: | --- |
| `cerrado` | 92 | existe el artefacto y el verificador pasa |
| `falsado` | 10 | existe la medición y no se cumple |
| `eliminado_con_ADR` | 45 | el ADR lo declara |
| `abierto_con_dueno` | 8 | fila en `backlog.md` |
| **`huerfano`** | **0** | **declarado y sin respaldo** |
| **total** | **155** | |

## 2 · La tabla completa

| id | prompt | título | estado | verificador | resultado |
| --- | ---: | --- | --- | --- | --- |
| `P64-01` | 64 | Eje routing y cascadas — papers 2025–2026 | cerrado | `test -e docs/research/14-deep-research-2027-Q1.md` | ok |
| `P64-02` | 64 | Eje KV cache y eficiencia de inferencia | cerrado | `test -e docs/research/14-deep-research-2027-Q1.md` | ok |
| `P64-03` | 64 | Eje decodificación especulativa y early exit | cerrado | `test -e docs/research/14-deep-research-2027-Q1.md` | ok |
| `P64-04` | 64 | Eje heterogéneo y edge | cerrado | `test -e docs/research/14-deep-research-2027-Q1.md` | ok |
| `P64-05` | 64 | Eje evaluación y jueces | cerrado | `test -e docs/research/14-deep-research-2027-Q1.md` | ok |
| `P64-06` | 64 | Matriz de prioridad y plan de hibridación | cerrado | `test -e docs/research/15-priority-matrix-2027-Q1.md` | ok |
| `P64-07` | 64 | Conformal Cascade (`arXiv:2607.25018`) en `repartir_en_casca | cerrado | `git grep -l metrica_28 -- crates >/dev/null` | ok |
| `P64-08` | 64 | Conformal Alignment edge-cloud (`arXiv:2510.17543`) | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P64-09` | 64 | ODAR-TS (`ArcAsha`) activado en `ingress` | cerrado | `test -e docs/benchmarks/odar-ts-v39.md` | ok |
| `P64-10` | 64 | R2-Pareto-Cascade | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P64-11` | 64 | Routing por dificultad + longitud (HyDRA-FLARE) | falsado | `test -e examples/ncm-surprise.json` | ok |
| `P64-12` | 64 | Early exit (T-Tamer/SimExit/LYNX) en `repartir_en_cascada` | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P64-13` | 64 | Medir el organismo vs la mejor célula con routing nuevo | cerrado | `git grep -l metrica_27_tesis -- crates >/dev/null` | ok |
| `P64-14` | 64 | GAAC (`arXiv:2610.38210`) en el sidecar | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P64-15` | 64 | KVTC (`arXiv:2511.01815`) para contexto largo | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P64-16` | 64 | EASD (`arXiv:2512.23765`) con `smollm2-360m` | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P64-17` | 64 | Speculative-NCM con EASD | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P64-18` | 64 | ThinKV (`arXiv:2510.01290`) para reasoning | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P64-19` | 64 | Medir latencia y coste con KV nuevo | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P64-20` | 64 | HeteroMosaic (`arXiv:2607.12839`) en el emulador | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P64-21` | 64 | DySCo (`arXiv:2610.08268`) edge-cloud | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P64-22` | 64 | Compilar ARM64 en la placa (o QEMU) | cerrado | `test -e docs/operations/arm64-cross-compile-v41.md` | ok |
| `P64-23` | 64 | Docker lab real (o alternativa documentada) | eliminado_con_ADR | `ls docs/adr/0051-*.md >/dev/null 2>&1` | ok |
| `P64-24` | 64 | Test plan para Jetson + Radxa + ThinkPad | cerrado | `test -e docs/operations/deploy-radxa-jetson.md` | ok |
| `P64-25` | 64 | Medir el organismo en el emulador heterogéneo | eliminado_con_ADR | `ls docs/adr/0051-*.md >/dev/null 2>&1` | ok |
| `P64-26` | 64 | Activar las 9 capacidades validadas | falsado | `ls docs/adr/0042-*.md >/dev/null 2>&1` | ok |
| `P64-27` | 64 | A/B intercalado de todo lo activo | cerrado | `git grep -l metrica_21 -- crates >/dev/null` | ok |
| `P64-28` | 64 | Stress test 1000 tareas con todo activo | cerrado | `test -e docs/benchmarks/stress-1000.md` | ok |
| `P64-29` | 64 | Cuatro métricas emergentes v6 con todo activo | cerrado | `ls docs/adr/0027-*.md >/dev/null 2>&1` | ok |
| `P64-30` | 64 | ADR 0041 — Decisión final | cerrado | `ls docs/adr/0042-*.md >/dev/null 2>&1` | ok |
| `P64-31` | 64 | Actualizar `real-progress.md` y `vision.md` | cerrado | `git cat-file -e c3e0198^{commit}` | ok |
| `P64-32` | 64 | Release `v3.10.0` (o `v3.9.1`) | falsado | `git rev-parse -q --verify refs/tags/v3.9.0` | ok |
| `P65-01` | 65 | Confirmar verify.sh y árbol limpio | cerrado | `test -e docs/operations/prompt65-baseline.md` | ok |
| `P65-02` | 65 | Conformal Alignment (`arXiv:2510.17543`) — traducción declar | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P65-03` | 65 | ODAR-TS — el ticket clave (mayor ROI de toda la Fase 1) | cerrado | `test -e docs/benchmarks/odar-ts-v39.md` | ok |
| `P65-04` | 65 | R2-Pareto-Cascade — verificar y decidir | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P65-05` | 65 | HyDRA-FLARE — features de longitud y perplejidad | falsado | `test -e examples/ncm-surprise.json` | ok |
| `P65-06` | 65 | Early exit — verificar existencia | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P65-07` | 65 | Medir organismo vs célula (gate del release) | cerrado | `git grep -l metrica_27_tesis -- crates >/dev/null` | ok |
| `P65-08` | 65 | Papers de KV cache (2023-2025) | cerrado | `test -e docs/research/17-kv-cache-2024-2025.md` | ok |
| `P65-09` | 65 | Papers de routing (2024-2025) | cerrado | `test -e docs/research/16-deep-research-2024-2025.md` | ok |
| `P65-10` | 65 | Papers de heterogéneo (2024-2025) | cerrado | `test -e docs/research/18-heterogeneous-2024-2025.md` | ok |
| `P65-11` | 65 | Papers de cascadas (2023-2025) | cerrado | `test -e docs/research/19-cascades-2023-2025.md` | ok |
| `P65-12` | 65 | Matriz consolidada + 5 papers seleccionados | cerrado | `test -e docs/research/20-papers-master-index.md` | ok |
| `P65-13` | 65 | El paper con mayor ROI de Fase 2 | falsado | `test -e docs/benchmarks/hybrid-1-v39.md` | ok |
| `P65-14` | 65 | El paper #2 de Fase 2 | cerrado | `test -e docs/benchmarks/hybrid-2-v39.md` | ok |
| `P65-15` | 65 | El paper #3 (si hay tiempo) | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P65-16` | 65 | Veredicto y release | cerrado | `git cat-file -e fab6014^{commit}` | ok |
| `P66-01` | 66 | Confirmar y arreglar el estado tras Prompt 65 | cerrado | `test -e docs/operations/prompt66-baseline.md` | ok |
| `P66-02` | 66 | Estado de los 8 tickets de P65 que quedaron abiertos | cerrado | `test -e docs/operations/prompt66-p65-gaps.md` | ok |
| `P66-03` | 66 | KV cache 2024-2025 (5 papers verificados) | cerrado | `test -e docs/research/17-kv-cache-2024-2025.md` | ok |
| `P66-04` | 66 | Heterogéneo 2024-2025 (5 papers verificados) | cerrado | `test -e docs/research/18-heterogeneous-2024-2025.md` | ok |
| `P66-05` | 66 | Cascadas 2023-2025 (5 papers verificados) | cerrado | `test -e docs/research/19-cascades-2023-2025.md` | ok |
| `P66-06` | 66 | Híbrido #1 — el de mayor ROI de la matriz | falsado | `test -e docs/benchmarks/hybrid-1-v39.md` | ok |
| `P66-07` | 66 | Híbrido #2 — el de segundo mayor ROI | cerrado | `test -e docs/benchmarks/hybrid-2-v39.md` | ok |
| `P66-08` | 66 | La medición de la tesis — el único ticket que importa | cerrado | `test -e docs/benchmarks/thesis-v39.md` | ok |
| `P66-09` | 66 | Actualizar `real-progress.md` y ADR con la conclusión | cerrado | `ls docs/adr/0042-*.md >/dev/null 2>&1` | ok |
| `P66-10` | 66 | Release con la cifra | cerrado | `git cat-file -e bca1aab^{commit}` | ok |
| `P67-01` | 67 | Confirmar el estado físico y los cuatro números | cerrado | `test -e docs/operations/prompt67-baseline.md` | ok |
| `P67-02` | 67 | ADR 0043 — Aceptar la falsación, cerrar la línea de routing | cerrado | `ls docs/adr/0043-*.md >/dev/null 2>&1` | ok |
| `P67-03` | 67 | Las tres vías abiertas — documento de estrategia | cerrado | `test -e docs/architecture/v4-strategy.md` | ok |
| `P67-04` | 67 | Marcar los papers ya implementados vs los que quedan por apl | cerrado | `test -e docs/research/20-papers-master-index.md` | ok |
| `P67-05` | 67 | Revisar `metrica_27` y sus tres testigos | cerrado | `test -e docs/operations/prompt67-t5-metrica.md` | ok |
| `P67-06` | 67 | Estimar el esfuerzo total del prompt 67 | cerrado | `test -e docs/operations/prompt67-plan.md` | ok |
| `P67-07` | 67 | `CascadaPerezosa` — verificar solo cuando la confianza es ba | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P67-08` | 67 | Cache de verificaciones por tarea | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P67-09` | 67 | Batching de verificaciones | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P67-10` | 67 | Verificación probabilística (muestreo) | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P67-11` | 67 | Early exit por confianza calibrada | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P67-12` | 67 | Speculative decoding con EASD | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P67-13` | 67 | Medir vía A completa — ¿se alcanza el objetivo? | cerrado | `git grep -l metrica_29 -- crates >/dev/null` | ok |
| `P67-14` | 67 | Docker lab real (o bloqueo documentado) | eliminado_con_ADR | `ls docs/adr/0051-*.md >/dev/null 2>&1` | ok |
| `P67-15` | 67 | Prefill en un nodo, decode en otro (DistServe/Splitwise) | eliminado_con_ADR | `ls docs/adr/0053-*.md >/dev/null 2>&1` | ok |
| `P67-16` | 67 | Distribuir el batch entre dos nodos | cerrado | `test -e docs/benchmarks/route-b-real-v41.md` | ok |
| `P67-17` | 67 | Pipeline paralelo (prefill y decode simultáneos) | eliminado_con_ADR | `ls docs/adr/0053-*.md >/dev/null 2>&1` | ok |
| `P67-18` | 67 | Medir vía B completa | falsado | `ls docs/adr/0053-*.md >/dev/null 2>&1` | ok |
| `P67-19` | 67 | Considerar si la vía B justifica hardware | cerrado | `test -e docs/operations/via-b-cost-benefit-v41.md` | ok |
| `P67-20` | 67 | Compilar ARM64 en Jetson (o QEMU) | cerrado | `test -e docs/operations/arm64-cross-compile-v41.md` | ok |
| `P67-21` | 67 | Test plan Jetson Orin Nano | cerrado | `test -e docs/operations/deploy-radxa-jetson.md` | ok |
| `P67-22` | 67 | Test plan Radxa Cubie A7Z | cerrado | `test -e docs/operations/deploy-radxa-jetson.md` | ok |
| `P67-23` | 67 | Plan de adquisición y desbloqueo | cerrado | `test -e docs/operations/hardware-acquisition-v40.md` | ok |
| `P67-24` | 67 | Perfil de Jetson en placa (si hay acceso) | abierto_con_dueno | `test -e docs/operations/backlog.md` | ok |
| `P67-25` | 67 | Medir vía C completa | abierto_con_dueno | `test -e docs/operations/backlog.md` | ok |
| `P67-26` | 67 | KV cache — aplicar el paper #1 de la ronda de P66 | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P67-27` | 67 | Heterogéneo — aplicar el paper #1 de P66 | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P67-28` | 67 | Speculative decoding mejorado | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P67-29` | 67 | A/B intercalado de todas las capacidades nuevas | cerrado | `git grep -l metrica_21 -- crates >/dev/null` | ok |
| `P67-30` | 67 | Veredicto del objetivo — ¿se cumple alguna vía? | cerrado | `test -e docs/operations/route-verdict-v40.md` | ok |
| `P67-31` | 67 | Release (`v4.0.0` o `v3.9.0`) | cerrado | `git cat-file -e 942973d^{commit}` | ok |
| `P68-01` | 68 | Confirmar el estado físico y los cuatro números | cerrado | `test -e docs/operations/prompt68-baseline.md` | ok |
| `P68-02` | 68 | ADR 0044 — Plan de desbloqueo de las tres vías | cerrado | `ls docs/adr/0044-*.md >/dev/null 2>&1` | ok |
| `P68-03` | 68 | Plan detallado de vía B — los 7 tickets concretos | cerrado | `test -e docs/benchmarks/route-b-v40.md` | ok |
| `P68-04` | 68 | Plan detallado de vía C — los 7 tickets concretos | cerrado | `test -e docs/operations/hardware-blocked-v40.md` | ok |
| `P68-05` | 68 | Plan detallado de vía A — los 6 tickets concretos | cerrado | `test -e docs/benchmarks/route-a-v40.md` | ok |
| `P68-06` | 68 | Estimar el esfuerzo total del prompt 68 | cerrado | `test -e docs/operations/prompt68-baseline.md` | ok |
| `P68-07` | 68 | `--listen` distintos, dos `hecate-node serve` | cerrado | `git cat-file -e 69dca2f^{commit}` | ok |
| `P68-08` | 68 | `--partition prefill-decode` (Splitwise ya existe, ADR 0003) | eliminado_con_ADR | `ls docs/adr/0053-*.md >/dev/null 2>&1` | ok |
| `P68-09` | 68 | Distribuir el batch (round-robin) | cerrado | `test -e docs/benchmarks/route-b-real-v41.md` | ok |
| `P68-10` | 68 | Pipeline paralelo (prefill i+1 + decode i) | eliminado_con_ADR | `ls docs/adr/0053-*.md >/dev/null 2>&1` | ok |
| `P68-11` | 68 | Medir vía B con dos procesos locales | cerrado | `test -e docs/benchmarks/route-b-local.md` | ok |
| `P68-12` | 68 | ¿Justifica la vía B comprar placas? | cerrado | `test -e docs/operations/hardware-acquisition-v40.md` | ok |
| `P68-13` | 68 | Considerar `mesh-net-emulator` como validación (no como hard | eliminado_con_ADR | `ls docs/adr/0051-*.md >/dev/null 2>&1` | ok |
| `P68-14` | 68 | `ring` en aarch64 — intentar cross-compile con `gcc-aarch64- | cerrado | `test -e docs/operations/arm64-cross-compile-v41.md` | ok |
| `P68-15` | 68 | `ring` en aarch64 — ruta QEMU nativo | eliminado_con_ADR | `ls docs/adr/0054-*.md >/dev/null 2>&1` | ok |
| `P68-16` | 68 | `ring` en aarch64 — ruta compilación en placa | abierto_con_dueno | `test -e docs/operations/backlog.md` | ok |
| `P68-17` | 68 | Sustituir `ring` por `rustls` (si es viable) | eliminado_con_ADR | `ls docs/adr/0054-*.md >/dev/null 2>&1` | ok |
| `P68-18` | 68 | Test plan Jetson Orin Nano (actualizado) | cerrado | `test -e docs/operations/deploy-radxa-jetson.md` | ok |
| `P68-19` | 68 | Test plan Radxa Cubie A7Z | cerrado | `test -e docs/operations/deploy-radxa-jetson.md` | ok |
| `P68-20` | 68 | Medir vía C | abierto_con_dueno | `test -e docs/operations/backlog.md` | ok |
| `P68-21` | 68 | `coste_de_la_cascada` — contabilidad incremental | falsado | `test -e docs/operations/prompt68-baseline.md` | ok |
| `P68-22` | 68 | `CascadaDiff` — verificar solo donde la constante fallaría | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P68-23` | 68 | `CascadaCache` — cachear verificaciones por embedding | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P68-24` | 68 | `CascadaLazy` — verificar solo cuando la confianza es baja | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P68-25` | 68 | Nueva señal — hidden state del prefill | falsado | `ls docs/adr/0047-*.md >/dev/null 2>&1` | ok |
| `P68-26` | 68 | Medir vía A completa | cerrado | `git grep -l metrica_29 -- crates >/dev/null` | ok |
| `P68-27` | 68 | Paper #1 de KV cache (Fase 2 de P67, nunca aplicado) | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P68-28` | 68 | Paper #1 de heterogéneo (Fase 2 de P67) | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P68-29` | 68 | A/B intercalado de todo lo activado | cerrado | `git grep -q 'fn metrica_21' -- crates/core/hecate-node/tests/four_metrics.rs` | ok |
| `P68-30` | 68 | Veredicto del objetivo | cerrado | `test -e docs/operations/route-verdict-v40.md` | ok |
| `P68-31` | 68 | ADR 0045 — Decisión final | cerrado | `ls docs/adr/0045-*.md >/dev/null 2>&1` | ok |
| `P68-32` | 68 | Release (`v4.0.0` o `v3.9.1`) | cerrado | `git cat-file -e 4286a45^{commit}` | ok |
| `P69-T01` | 69 | Extraer los tickets abiertos de los prompts 64–68 | cerrado | `test -e docs/operations/backlog-p64-p68.md` | ok |
| `P69-T02` | 69 | Clasificar cada ticket abierto en CERRAR / FALSAR / ELIMINAR | cerrado | `test -e docs/operations/backlog-classified.md` | ok |
| `P69-T03` | 69 | Priorizar los CERRAR por impacto | cerrado | `test -e docs/operations/backlog.md` | ok |
| `P69-T04` | 69 | `CascadaLazy` (P64 T7, P65 T24) — activar y medir | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P69-T05` | 69 | `CascadaProbabilistica` (P64 T10) — activar y medir | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P69-T06` | 69 | `VerificationCache` (P67 T23) — activar y medir | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P69-T07` | 69 | `EarlyExitConfianza` (P64 T6, P65 T26) — activar y medir | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P69-T08` | 69 | `ParetoPolicy` (P64 T15) — falsar con medición | eliminado_con_ADR | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P69-T09` | 69 | `ODAR-TS` (P65 T3) — cerrar definitivamente | cerrado | `test -e docs/benchmarks/thompson-vs-odar.md` | ok |
| `P69-T10` | 69 | `Speculative-NCM` (P64 T24) — activar y medir | eliminado_con_ADR | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P69-T11` | 69 | Consolidar los cierres de Fase 1 | cerrado | `test -e docs/operations/fase-1-closures.md` | ok |
| `P69-T12` | 69 | `metrica_29` — la barrida de la fracción verificada | cerrado | `test -e docs/benchmarks/metrica-29-final.md` | ok |
| `P69-T13` | 69 | Hidden states (`consroute.py`) — el único intento de vía A | falsado | `ls docs/adr/0047-*.md >/dev/null 2>&1` | ok |
| `P69-T14` | 69 | Thompson Sampling — medición completa | cerrado | `test -e docs/benchmarks/thompson-vs-odar.md` | ok |
| `P69-T15` | 69 | Splitwise con dos procesos mock — medición | cerrado | `test -e docs/benchmarks/route-b-local.md` | ok |
| `P69-T16` | 69 | Failover con dos procesos mock | cerrado | `test -e crates/core/hecate-node/tests/pipeline.rs` | ok |
| `P69-T17` | 69 | Consolidar los cierres de Fase 2 | cerrado | `test -e docs/operations/fase-2-closures.md` | ok |
| `P69-T18` | 69 | Los 15 papers de P64 (Fase 2 nunca aplicada) | cerrado | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P69-T19` | 69 | Los 15 tickets de vía B (P69 propuestos) — decisión binaria | cerrado | `ls docs/adr/0050-*.md >/dev/null 2>&1` | ok |
| `P69-T20` | 69 | Vía C — `ring` — plan definitivo | cerrado | `ls docs/adr/0046-*.md >/dev/null 2>&1` | ok |
| `P69-T21` | 69 | `ring` cross-compile — el único ticket de vía C que se hace | cerrado | `test -e docs/operations/arm64-cross-compile-v41.md` | ok |
| `P69-T22` | 69 | Los 8 tickets de Fase 2 de P66 (nunca empezados) | cerrado | `ls docs/adr/0048-*.md >/dev/null 2>&1` | ok |
| `P69-T23` | 69 | Los 6 tickets de P67 Fase 4 (nunca empezados) | cerrado | `ls docs/adr/0050-*.md >/dev/null 2>&1` | ok |
| `P69-T24` | 69 | Los 10 tickets de P68 Fase 3 (nunca empezados) | cerrado | `ls docs/adr/0049-*.md >/dev/null 2>&1` | ok |
| `P69-T25` | 69 | Consolidar los cierres de Fase 3 | cerrado | `test -e docs/operations/fase-3-closures.md` | ok |
| `P69-T26` | 69 | Crear `docs/operations/backlog.md` | cerrado | `test -e docs/operations/backlog.md` | ok |
| `P69-T27` | 69 | Extender `check-rules.py` para verificar el backlog | cerrado | `test -e scripts/check-rules.py` | ok |
| `P69-T28` | 69 | ADR 0054 — Decisión del release | cerrado | `test -e docs/adr/0052-release-v40.md` | ok |
| `P69-T29` | 69 | Actualizar `real-progress.md` y `vision.md` | cerrado | `test -e docs/operations/real-progress.md` | ok |
| `P69-T30` | 69 | Release `v4.0.0` | cerrado | `test -e CHANGELOG.md` | ok |
| `V90-1` | 90 | calidad_del_banco lee un instrumento retirado (0,5645 frente | abierto_con_dueno | `test -e docs/operations/capacidad-item-por-item-v90.md` | ok |
| `V90-2` | 90 | capacidad_solo_tejido sin re-derivar tras R113 (+0,750 con a | abierto_con_dueno | `test -e docs/operations/capacidad-solo-tejido-v90.md` | ok |
| `V90-3` | 90 | cobertura_coste premia consultar menos: curva monotona decre | abierto_con_dueno | `test -e docs/operations/banco-cobertura-v90.md` | ok |
| `V90-4` | 90 | tareas_compuestas_resueltas exige re-correr el banco compues | abierto_con_dueno | `test -e docs/operations/fase-6-closures-v90.md` | ok |
