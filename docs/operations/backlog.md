# Backlog gestionado

> **Regla 25 (ADR 0045):** en cualquier momento hay **como máximo quince** tickets abiertos. Cada uno
> tiene dueño (el archivo donde vive el trabajo), fecha límite, criterio de cierre y criterio de
> eliminación. Si se abre uno, se cierra otro.
>
> **Regla 26:** un ticket sin dueño no existe. Una fila sin fecha tampoco.
>
> **Regla 27:** un ticket que no se va a hacer se elimina **con ADR**, no desaparece.
>
> Este documento es el único backlog. Los tickets de los prompts 64 a 68 están inventariados en
> [`backlog-p64-p68.md`](backlog-p64-p68.md) y clasificados en
> [`backlog-classified.md`](backlog-classified.md).

## 1 · Los tickets abiertos

Hay **11 abiertos**, de los 121 tickets heredados. Los otros 110 están cerrados (63), falsados (7) o
eliminados con ADR (31), más los 10 bloqueados que aquí aparecen como filas con su condición.

| id | título | abierto_en | dueño | deadline | estado | criterio_cierre | criterio_eliminacion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `B4` | dos `llama-server` reales, uno por nodo, y medir la vía B | 2026-11-02 | `crates/core/hecate-node/src/main.rs` | 2026-W47 | abierto | `p50 ≤ 1430 ms` con `/health` de un modelo cargado (Regla 22) | si un `llama-server` no arranca en esta máquina, ADR 0050 lo declara y la vía B se cierra |
| `B1` | reparto prefill/decode entre los dos nodos | 2026-11-02 | `crates/core/mesh-scheduler/src/partition.rs` | 2026-W48 | abierto | el flag existe y `B4` se mide con él | si `B4` no llega a medirse, ADR 0050 |
| `B2` | reparto del batch en round-robin | 2026-11-02 | `crates/core/mesh-orchestrator/src/lib.rs` | 2026-W49 | abierto | 40 tareas con desviación < 5 % del reparto ideal | si el reparto no mueve `p50`, ADR 0050 |
| `B3` | pipeline: prefill de i+1 con decode de i | 2026-11-02 | `crates/core/hecate-node/src/ingress.rs` | 2026-W50 | abierto | `p50` menor que `B2` en la misma sesión | si no baja de `B2`, ADR 0050 |
| `B5` | decidir si la vía B justifica comprar placas | 2026-11-02 | `docs/operations/hardware-acquisition-v40.md` | 2026-W51 | abierto | decisión escrita con la cifra de `B4` | no aplica: una decisión siempre se puede escribir |
| `C1` | `cargo check --target aarch64-unknown-linux-gnu` | 2026-11-02 | `scripts/build-aarch64.sh` | 2026-W47 | abierto | binario ARM64, o el error reproducido en ADR 0046 | con `C6` hecho y `ring` fuera, el ticket deja de existir |
| `C6` | sustituir `ring` por `rustls` | 2026-11-02 | `crates/core/mesh-worker-net/Cargo.toml` | 2026-W48 | abierto | `C1` compila sin `ring` | si el coste supera el de un toolchain cruzado, ADR 0046 lo difiere |
| `C4` | medir la vía C con `uname -a` de placa | 2026-11-02 | `docs/operations/deploy-radxa-jetson.md` | 2026-W52 | abierto | `uname -a` + informe de 40 tareas en la placa | sin placa, ADR 0046 (ya escrito) |
| `C3` | perfil medido en placa | 2026-11-02 | `docs/operations/deploy-radxa-jetson.md` | 2026-W52 | abierto | perfil de la placa, no de esta máquina | sin placa, ADR 0046 |
| `C2` | QEMU nativo | 2026-11-02 | `scripts/build-aarch64.sh` | 2026-W51 | abierto | `uname -a` aarch64 bajo QEMU + 40 tareas | si `C1` se resuelve antes, ADR 0046 lo elimina |
| `C5` | laboratorio Docker real | 2026-11-02 | `scripts/check_docker_lab.py` | 2026-W52 | abierto | red entre nodos creada y `test-failover.sh` en verde | sin motor Docker, ADR 0051 lo elimina |

Once filas: **cuatro por debajo del límite**. La holgura es deliberada — una regla que se cumple al
límite se rompe con el siguiente ticket.

## 2 · Cómo se usa

- **Abrir** un ticket exige cerrar otro en el mismo commit. El límite no es un objetivo: es una
  restricción.
- **Cerrar** un ticket exige su criterio de cierre cumplido, con la cifra o el test en el commit.
- **Eliminar** un ticket exige un ADR con lo que se intentó, por qué no se hace y cuándo se reabriría.
- **Un ticket bloqueado sigue siendo un ticket abierto.** No se esconde en una lista aparte; se le
  pone condición de cierre y fecha, y cuenta para el límite.

## 3 · El registro de lo eliminado

| ADR | qué cubre | filas |
| --- | --- | ---: |
| [0046](../adr/0046-route-c-ring-and-arm64.md) | vía C: `ring`, ARM64, QEMU, placa | 8 bloqueadas |
| [0048](../adr/0048-papers-applied-and-closed.md) | papers de eficiencia de inferencia | 15 |
| [0049](../adr/0049-capacities-that-never-existed.md) | capacidades que nunca existieron | 14 |
| [0051](../adr/0051-hardware-is-not-simulated.md) | simulación de hardware y laboratorio Docker | 2 (+2 bloqueadas) |

## 4 · Revisión

| fecha | abiertos | qué cambió |
| --- | ---: | --- |
| 2026-11-02 | **11** | primera vez que hay un backlog con límite: 121 heredados → 11 trabajos únicos |
