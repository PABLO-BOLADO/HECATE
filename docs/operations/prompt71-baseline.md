# Prompt 71 · estado de partida, medido antes de tocar nada

> Fase 0 es bloqueante: si estos números no están fijados antes de abrir la vía D, cualquier avance es
> incomparable. Todos salen de un comando que está aquí, no de un documento anterior.

## 1 · Las cuatro notas del bar

De `crates/core/hecate-node/tests/four_metrics.rs`, `metrica_27_tesis`:

| política | nota | tokens | desvíos |
| --- | ---: | ---: | ---: |
| constante (la célula que siempre gana) | **0,5645** | 11,8 | 0 |
| `utility_matching` | 0,5282 | 15,5 | 60 |
| `ODAR` | 0,5645 | 11,8 | 0 |
| `ODAR-TS` (Thompson) | 0,4789 | 16,4 | 54 |
| oráculo | **0,6154** | 16,5 | 75 |

El margen disponible es **0,5645 → 0,6154 = 0,0509**, y sigue estando fuera del alcance de cualquier
señal anterior a la respuesta (ADR 0042, 0047). La cascada, en `metrica_29`, baja a **21,5 tokens** con
nota 0,6009; el objetivo de la Fase 2 es 15 tokens sin bajar de 0,599.

`metrica_30_estabilidad_del_bandido` cierra la duda de si Thompson pierde por una semilla: 5 semillas
[1, 7, 42, 2026, 999 983] → notas [0,4331, 0,5154, 0,4688, 0,4789, 0,4516], media 0,4696, σ 0,0277.
**La mejor semilla sigue por debajo de la constante.** No se rescata.

## 2 · Las tres vías que no se cumplieron

| vía | qué era | estado | documento |
| --- | --- | --- | --- |
| A | estado oculto como señal de enrutado | **falsada**: AUC 0,7563, IC95 [0,6605, 0,8449], cruza 0,80 | ADR 0047 |
| B | dividir cómputo entre dos nodos | **falsada**: p50 2 186 ms frente a 1 430 (−4,7 %, no el 23 % que pedía) | ADR 0053 |
| C | dos placas ARM64 | **sin medir**: el binario cross-compila (7 247 808 B, `e_machine=0x00b7`) pero no hay placa | ADR 0054 |

La vía B se midió por primera vez con inferencia real en el prompt 70: −4,7 %, IC95 [−169, −23] ms,
P(mejor) = 1,0. Mejora, pero 756 ms por encima del objetivo. Causa medida: los dos nodos comparten CPU
y memoria, así que repartir hilos no añade cómputo. `B1`/`B3` atacaban el reparto de CPU cuando el cuello
es la memoria.

## 3 · Qué hay de failover hoy

**Nada en el camino de la petición.** `CellFailover` (en `mesh-orchestrator`) elige célula del banco de
calidad sobre un volcado estático; `git grep "CellFailover" -- crates/core/hecate-node/src/ingress.rs`
devuelve **cero**. Lo que sí hay es `PeerReliability`, un cortacircuitos por par con umbral **3** y
espera **30 s**, y un cliente HTTP **sin reintentos** (línea 12 de `ingress.rs`).

Detalle completo en [`failover-current-state.md`](failover-current-state.md).

## 4 · El hardware disponible

| pieza | qué hay | verificado |
| --- | --- | --- |
| motor | `llama-server` `0.7.0-dev`, build 1, commit `19cce69`, GNU 16.2.0, Windows AMD64 | `--version` |
| modelos | **6 GGUF**, 5 475 155 776 B en total, 5 contestan | [`model-inventory-v41.md`](model-inventory-v41.md) |
| placa ARM64 | **ninguna** | ADR 0054 |
| segunda máquina | **ninguna** | — |
| cross-compile | `zig 0.17.0` + `cargo-zigbuild`, `aarch64-unknown-linux-gnu` en verde | 7 247 808 B, ELF64 |

## 5 · Estado del repositorio al empezar

```
git describe --tags        v4.0.1
git rev-parse HEAD         2a80697058c2140c1353e08d68e38241279e6826
git status --porcelain     (vacío)
bash scripts/verify.sh     25/25 en verde
```

`version 4.0.1` · `rust_tests 1316` · `python_tests 784` · `docs_count 296` · `adr_count 54` ·
`verify_steps 25` · progreso real **36,56 %**.

Inventario de tickets: **151**, con 92 cerrados, 10 falsados, 45 eliminados con ADR, 4 abiertos con
dueño y **0 huérfanos** (`python scripts/audit-tickets.py --solo-recuento`).

## 6 · Reglas nuevas de este prompt

- **R33 · Una vía por release.** `v4.1.0` abre **una** ruta nueva, la D. No se abren dos y se cierra
  la que salga mejor.
- **R34 · La compra de hardware espera fuera del backlog.** Ninguna vía puede depender de que se compre
  una placa para cerrarse; si depende, se declara bloqueada y no entra en el recuento.
- **R35 · El release premia el avance sustancial, no el volumen.** Treinta y dos tickets cerrados sin
  mover una métrica no hacen un release; un umbral medido que cambia de estado, sí.
