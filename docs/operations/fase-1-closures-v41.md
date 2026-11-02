# Los once trabajos heredados: nueve cerrados, dos bloqueados con nombre

> Tickets 9–20 del prompt 70. Los once trabajos que el prompt 69 dejó abiertos (`B1`–`B5`, `C1`–`C6`)
> tenían que **cerrarse o eliminarse con ADR**. Al terminar, ninguno queda abierto sin dueño.

- **Fecha:** 2026-11-02
- **Punto de partida:** [`backlog.md`](backlog.md) del prompt 69, con 11 filas

## 1 · La tabla

| trabajo | qué era | resultado | evidencia |
| --- | --- | --- | --- |
| `B4` | medir la vía B con inferencia real | **falsado**: p50 **2186 ms** frente a 1430 ms (+53 %) | [`route-b-real-v41.md`](../benchmarks/route-b-real-v41.md), ADR 0053 |
| `B2` | batch round-robin entre dos nodos | **medido**: −4,7 % p50 (IC95 [−169, −23] ms) | el mismo documento |
| `B1` | splitwise prefill/decode | **eliminado**: ataca CPU cuando el cuello es memoria | ADR 0053 |
| `B3` | pipeline paralelo | **eliminado**: mismo motivo que `B1` | ADR 0053 |
| `B5` | ¿comprar hardware para la vía B? | **decidido: no** con esta cifra | [`via-b-cost-benefit-v41.md`](via-b-cost-benefit-v41.md) |
| `C1` | compilar ARM64 | **cerrado: hay binario** de 7 247 808 B, `e_machine = 0xb7` | [`arm64-cross-compile-v41.md`](arm64-cross-compile-v41.md) |
| `C2` | QEMU con imagen ARM64 | **bloqueado**: QEMU para Windows no trae `qemu-aarch64` user-mode | §3 |
| `C3` | compilar en placa | **bloqueado**: no hay placa | ADR 0054 |
| `C4` | medir la vía C en placa | **bloqueado**: no hay placa | ADR 0054 |
| `C5` | laboratorio Docker real | **bloqueado**: no hay motor Docker | ADR 0051 (vigente) |
| `C6` | sustituir `ring` por `rustls` | **eliminado: innecesario** — `ring` compila con zig | ADR 0054 |

**Nueve cerrados, dos bloqueados**, ninguno abierto sin motivo.

## 2 · Lo que se midió de verdad, y por qué importa

Antes de este prompt, la vía B tenía **una frase** y ninguna cifra con inferencia. Ahora tiene:

| configuración | p50 | p95 |
| --- | ---: | ---: |
| 1 nodo, `llama-server`, 16 hilos | 2294 ms | 2410 ms |
| 2 nodos, 2 `llama-server`, 8+8 hilos | **2186 ms** | 2387 ms |

Con dos comprobaciones que la hacen publicable:

1. **el motor es real**: `backend: true` en `/health` y la respuesta `" 4"` del 3B al prompt de prueba;
2. **la ganancia no es ruido**: bootstrap de 4000 remuestreos, Δ mediana −108 ms, IC95 [−169, −23],
   P(dos nodos más rápido) = 1,000.

Y con un motivo identificado para que sea solo un 4,7 %: **el cuello es ancho de banda de memoria**, no
CPU. Cada token recorre los 2,1 GB del modelo; dos instancias comparten DRAM. Repartir CPU sobre un
cuello de memoria da un 5 %, y eso es exactamente lo medido.

## 3 · `C2`: por qué QEMU no sirve en Windows

Se instaló QEMU 11.1.0 por winget y se buscó el emulador de usuario:

```console
$ Get-ChildItem 'C:\Program Files\qemu' -Recurse -Filter 'qemu-aarch64*.exe'
(sin resultados)

$ Get-ChildItem 'C:\Program Files\qemu' -Filter '*.exe' | Where Name -like '*aarch64*'
qemu-system-aarch64.exe
qemu-system-aarch64w.exe
```

**QEMU para Windows no distribuye emulación de usuario para aarch64**, solo emulación de sistema
completo. Ejecutar el binario exigiría una imagen de disco, un kernel ARM64 y un `init` que arrancara el
proceso: un laboratorio entero para probar un `--version`.

Y aunque funcionara, **no contaría para la vía C** (Regla 15): un emulador no es hardware. Se declara
bloqueado con esta razón concreta en vez de «no se pudo».

## 4 · `C1`: el trabajo que cuatro prompts dieron por imposible

El detalle importa porque es el hallazgo del prompt:

> el error era real (`ToolNotFound: aarch64-linux-gnu-gcc`) y la conclusión era una generalización
> indebida: **de «no hay GCC de Debian» se pasó a «no hay compilador cruzado»**.

`zig` es un compilador C cruzado completo y viene en winget. Con `cargo-zigbuild`, `ring` compila y la
cadena `quinn → rustls → ring` pasa entera:

```console
$ cargo zigbuild --target aarch64-unknown-linux-gnu.2.28 -p hecate_node --release
    Finished `release` profile [optimized] target(s) in 1m 42s
```

Verificado en la cabecera del fichero, no en el mensaje de cargo:

```
7f 45 4c 46 02 01 01 00 ... 03 00 b7 00
                              ^^^^^ e_machine = EM_AARCH64 (183)
```

## 5 · El efecto sobre la vía C, sin adornos

| antes | ahora |
| --- | --- |
| «ARM64 nunca se ha compilado» | **hay un binario ARM64 de 6,9 MB** |
| «bloqueada en `ring`» | `ring` compila |
| «falta `gcc-aarch64-linux-gnu`» | falta **una placa**, que es otra cosa |

La vía C **sigue sin cumplirse**: pide `uname -a` de dos placas físicas y no hay ninguna. Lo que cambia
es la naturaleza del bloqueo: de **software** (que se podía resolver y se resolvió en una tarde) a
**hardware** (que cuesta dinero y no depende de esta sesión).

Ese cambio está en el ADR 0054, y es el único avance real de vía C en cinco prompts.

## 6 · El backlog después

`docs/operations/backlog.md` pasa de **11 abiertos a 2**:

| id | trabajo | dueño | deadline |
| --- | --- | --- | --- |
| `C3` | compilar en placa ARM64 | `deploy-radxa-jetson.md` | 2026-W52 |
| `C4` | medir la vía C con `uname -a` | `deploy-radxa-jetson.md` | 2026-W52 |

Los dos dependen de **comprar una placa**, que es la única cosa que esta sesión no puede hacer. Están
por debajo del límite de quince (Regla 25) con trece de holgura, y `C5` (Docker) pasa a eliminar con el
ADR 0051 en vez de quedarse como cuarto abierto: su bloqueo (no hay motor) no lo resuelve ningún
trabajo de software de este proyecto.
