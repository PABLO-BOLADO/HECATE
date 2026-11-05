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

Hay **cinco abiertos** al terminar el prompt 73. Al empezar el prompt 70 había once (`B1`–`B5`,
`C1`–`C6`); los otros seis están medidos, falsados o eliminados con ADR, y cada uno con su cifra
([`fase-1-closures-v41.md`](fase-1-closures-v41.md)). Del inventario completo de 151 tickets, 147 están
resueltos y los 4 restantes son estas dos filas contadas dos veces (un ticket por prompt de origen).

| id | título | abierto_en | dueño | deadline | estado | criterio_cierre | criterio_eliminacion |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `C3` | compilar y perfilar `hecate-node` en una placa ARM64 | 2026-11-02 | `docs/operations/deploy-radxa-jetson.md` | cuando A o B (ADR 0061) | bloqueado_decisión | `uname -a` de la placa + `profile` medido en ella | si la placa no se compra, ADR 0054 lo declara cerrado por decisión |
| `C4` | medir la vía C: dos placas, `uname -a` y 40 tareas | 2026-11-02 | `docs/operations/deploy-radxa-jetson.md` | cuando A o B (ADR 0061) | bloqueado_decisión | dos `uname -a` distintos + informe de 40 tareas | sin dos placas, la vía C queda declarada como no medida (ADR 0054) |
| `D3` | medir los dos escenarios de caída que faltan y el RTO en dos equipos | 2026-11-02 | `scripts/measure-failover.py` + `docs/benchmarks/route-d-v41.md` | 2026-W49 | abierto | (a) secundario caído y (b) ambos caídos con 503 en <100 ms, medidos; y el RTO en dos placas con `uname -a` de las dos | sin segunda máquina, (a) y (b) se publican igual y el RTO se queda declarado como no medido (ADR 0058) |
| `E1` | WiFi, Bluetooth y movil como interfaces de primera (Regla 34) | 2026-11-02 | `crates/core/mesh-worker-net/src/` + `examples/interfaces.json` | 2026-W50 | abierto | `impl TransportStream for` en `wifi.rs` y `bt.rs`, y `interfaces_de_primera` de 0,40 a 0,60 o mas | si en esta maquina no hay radio, se implementa con el emulador y se declara simulado (Regla 10) |

**`D1` cerrado con medición en el prompt 73.** `metrica_29_frontera_de_la_cascada` barren 29 fracciones
(0,02 a 0,92 y **ninguna** da las tres condiciones a la vez: score ≥ 0,5645 **con** tokens ≤ 11,76
y p50 ≤ 2 859 ms. La primera fila ya paga **11,77 tokens** con un margen de 0,01, y no es cuestión de
afinar: el modelo de coste **suma todos los intentos**, así que verificar una sola tarea pone los
tokens por encima de la constante. La condición le es imposible a una cascada **por construcción**.
→ [`../benchmarks/cascada-frontera-v41.md`](../benchmarks/cascada-frontera-v41.md)

**`D2` cerrado con medición en el prompt 73.** La nota de los cinco modelos está medida y
`Llama-3.2-3B` pierde **4,6 %** frente al primario, por debajo del 10 % que la fila pedía.
→ [`../operations/prompt73-closure.md`](prompt73-closure.md) §1, `examples/model-quality.json`

**`E3` cerrado con medición en el prompt 73.** Las 14 palancas del motor medidas con A/B intercalado:
**8 mueven un número y se aplican, 4 se revierten, 2 no arrancan**.
→ [`../benchmarks/motor-levers-v41.md`](../benchmarks/motor-levers-v41.md), `examples/motor-levers.json`

**`E2` cerrado en el prompt 73.** La nota de los cinco modelos sobre las 140 tareas está medida y
publicada en `examples/model-quality.json`: **qwen2.5-3b 0,5968** · **Llama-3.2-3B 0,5694** ·
qwen2.5-0.5b 0,4805 · qwen2.5-coder-0.5b 0,4530 · SmolLM2-135M 0,2995. El criterio de cierre se
cumple por los dos lados: hay nota para los cinco y **`Llama-3.2-3B` pierde 4,6 %** frente al
primario, por debajo del 10 % que la fila pedía.

**`D1` sigue abierto y ahora se sabe por qué.** El mejor secundario mide 0,5694 de nota global, por
debajo de los 0,599 que la cascada necesita en las tareas donde el primario falla. Construir la
cascada antes de tener un secundario que aporte sería construir el aparato y llamar «medición» a lo
que devuelva.

**Cinco abiertos** al cerrar el prompt 73: los dos de la vía C (`C3`, `C4`, bloqueados por el
ADR 0061), la frontera de la cascada (`D1`), la elección del secundario (`D2`) y los transportes que
el hardware difiere (`E1`). `E2` se cerró con medición en esta ronda; `D3` sigue abierto y su parte
medible está publicada. Ninguno se queda en «en curso»: cada uno declara qué lo cierra o qué lo
elimina.

De los once que había al empezar el prompt 70, los nueve restantes están cerrados con su medición o
eliminados con ADR ([`fase-1-closures-v41.md`](fase-1-closures-v41.md)):

| cerrado o eliminado | cómo |
| --- | --- |
| `B4` | **falsado**: p50 2186 ms frente a 1430 (ADR 0053) |
| `B2` | **medido**: −4,7 % p50, IC95 [−169, −23] ms |
| `B1`, `B3` | **eliminados**: atacan CPU cuando el cuello es memoria (ADR 0053) |
| `B5` | **decidido**: no comprar con esta cifra (`via-b-cost-benefit-v41.md`) |
| `C1` | **cerrado**: binario ARM64 de 7 247 808 B, `e_machine = 0xb7` |
| `C6` | **eliminado**: `ring` compila con zig; el cambio de crypto no hace falta (ADR 0054) |
| `C2` | **bloqueado**: QEMU para Windows no trae emulación de usuario aarch64 |
| `C5` | **eliminado**: Docker exige un motor que esta máquina no tiene (ADR 0051) |

Los dos que quedan dependen de **comprar una placa**, que es lo único que ninguna sesión de software
puede hacer. La holgura es de trece tickets por debajo del límite.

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
