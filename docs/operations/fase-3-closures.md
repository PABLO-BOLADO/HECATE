# Prompt 69 · Fase 3 — los cierres por decisión

> Tickets 18 a 25. La promesa: **cerrar formalmente lo que no se va a hacer**, con ADR. Es la fase que
> el prompt llama «la más importante» y tiene razón por un motivo que no dice: el problema de este
> proyecto no era el trabajo pendiente, era la lista.

## La tabla

| ticket | qué pedía | acción | resultado | estado |
| --- | --- | --- | --- | --- |
| **T18** | los 15 papers de P64 (fase 2 nunca aplicada) | `git grep` de los 18 nombres en código y en prosa | **2 aplicados**, **0 aplicables** con señal, **15 eliminados** | **cerrado** (ADR 0048) |
| **T19** | decidir qué se hace de la vía B | cinco trabajos ordenados por dependencia, `B4` como entrada | **5 abiertos**, 9 filas de P67/P68 deduplicadas | **cerrado** (ADR 0050) |
| **T20** | el plan definitivo de `ring` | error reproducido y tres rutas con coste y riesgo | **C1 abierta**, **C6 diferida**, **C2/C3/C4 bloqueadas** | **cerrado** (ADR 0046) |
| **T21** | `ring` cross-compile, «el único de vía C que se hace» | `cargo check --target aarch64-unknown-linux-gnu` | `ToolNotFound: aarch64-linux-gnu-gcc`; sin distro WSL, sin zig, sin clang, sin qemu | **bloqueado con el error citado** (`C1` en backlog) |
| **T22** | los 8 tickets de fase 2 de P66 | = T18: son papers | 15 eliminados, 0 aplicables | **cerrado** (ADR 0048) |
| **T23** | los 6 tickets de fase 4 de P67 | = T18 + T19 | papers a 0048, vía B a 0050 | **cerrado** (0048 y 0050) |
| **T24** | los 10 tickets de fase 3 de P68 | capacidades inexistentes + vía B + `ring` | 0049, 0050 y 0046 | **cerrado** (0046, 0049 y 0050) |
| **T25** | consolidar | este documento | | **cerrado** |

## Lo que la fase cierra, en números

| ADR | filas | qué elimina o limita |
| --- | ---: | --- |
| [0046](../adr/0046-route-c-ring-and-arm64.md) | 8 bloqueadas + 1 diferida | vía C: `ring`, ARM64, QEMU, placa |
| [0048](../adr/0048-papers-applied-and-closed.md) | 15 | papers de eficiencia de inferencia |
| [0049](../adr/0049-capacities-that-never-existed.md) | 14 | capacidades que nunca existieron |
| [0050](../adr/0050-route-b-scope.md) | 9 deduplicadas a 5 | vía B: alcance y lo que no se hace |
| [0051](../adr/0051-hardware-is-not-simulated.md) | 2 + 2 bloqueadas | simulación de hardware y laboratorio Docker |

## T21: el ticket que el prompt daba por hecho y no se pudo hacer

El prompt decía: «es la ruta más barata. Si falla, la vía C se cierra hasta comprar placas». Se intentó
y **falló en el mismo sitio que en el prompt 68**, con el error literal:

```console
$ cargo check -p mesh-worker-net --target aarch64-unknown-linux-gnu
cargo:warning=Compiler family detection failed due to error: ToolNotFound: failed to find tool
  "aarch64-linux-gnu-gcc": program not found
error occurred in cc-rs: failed to find tool "aarch64-linux-gnu-gcc": program not found
```

Y el inventario de herramientas de la misma sesión: `rustup target` **instalado**; `aarch64-linux-gnu-gcc`,
`clang`, `zig`, `qemu-aarch64` **ninguno**; WSL 2 presente **sin distribución**.

La conclusión del ADR 0046 es que **no se cierra la vía C**: se queda con una ruta abierta (`C1`,
instalar un compilador cruzado) porque su coste es una descarga y su resultado es binario. Cerrarla
sería mentir sobre lo que falta; dejarla como estaba sería no decir qué falta.

## T22/T23/T24: por qué tres tickets se resuelven con los mismos ADR

Porque no eran tres grupos de trabajo: eran **el mismo trabajo contado tres veces**. Los «8 tickets de
fase 2 de P66» son papers; los «6 de fase 4 de P67» son papers más vía B; los «10 de fase 3 de P68» son
capacidades inexistentes más vía B más `ring`. Al deduplicar, los 24 tickets se convierten en **tres
ADRs y una tabla**.

Ese es el hallazgo de la fase: **el backlog crecía porque cada prompt volvía a abrir lo que el anterior
había dejado sin decidir**. Decidir una vez, con ADR y con condición de reapertura, es lo que corta el
bucle.
