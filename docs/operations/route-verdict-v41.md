# Veredicto de las tres vías — `v4.1.0` → `v4.0.1`

> Ticket 33 del prompt 70. Se decide con la regla 31 del [ADR 0055](../adr/0055-no-orphan-tickets.md):
> el release premia **cierre verificado**, no volumen. Primero el inventario, después las vías.

## 1 · El inventario

| condición | medida | ¿cumple? |
| --- | --- | :-: |
| 0 huérfanos | **0 de 151**, con el verificador de cada fila ejecutado | **sí** |
| abiertos con dueño coinciden con el backlog | **4 filas = 2 trabajos** (`C3`, `C4`) | **sí** |
| verificadores que pasan | **151 de 151** | **sí** |

**El inventario son 151 tickets, no 158.** Contados desde los títulos de los prompts originales: 32 +
16 + 10 + 31 + 32 = **121** heredados de los prompts 64 a 68, más **30** del prompt 69. El enunciado
del prompt 70 suma «121 + 32» y el prompt 69 tuvo treinta. Los siete que sobran no se ajustan: se
publican.

Lo que sí se puede afirmar sin asterisco: **cada una de las 151 filas tiene una orden de shell que la
respalda, y las 151 pasan al ejecutarse.**

## 2 · Las tres vías

| vía | umbral | resultado medido | ¿cumple? |
| --- | --- | --- | :-: |
| **A** · eficiencia | score ≥ 0,6009 con ≤ 14,8 tokens, o señal con AUC > 0,80 | cascada: **21,5 tokens** (frontera monótona). Señal previa: **AUC 0,7671**, IC95 [0,6713, 0,8502] | **no** |
| **B** · paralelismo | `p50 ≤ 1430 ms` con `score ≥ 0,5645` e inferencia real | **2186 ms** con dos nodos frente a 2294 con uno: **−4,7 %**, IC95 [−169, −23] ms | **no** |
| **C** · hardware | `uname -a` de ≥2 placas | **no hay placa**. Sí hay **binario ARM64 real** de 7 247 808 B | **no** |

### Vía B: la primera medición con inferencia real del proyecto

`llama-server` 0.7.0-dev con el `qwen2.5-3b` de 2 104 932 768 B — el mismo que produjo el 0,5645 del
banco — en dos `hecate-node serve` conectados por `--ingress-seed`, 40 tareas, 16 hilos repartidos:

| configuración | p50 | p95 |
| --- | ---: | ---: |
| 1 nodo, 16 hilos | 2294,1 ms | 2410,0 ms |
| 2 nodos, 8 + 8 hilos | **2186,3 ms** | 2386,8 ms |

**La ganancia es real y es pequeña**: −107,8 ms de p50, IC95 [−169, −23] sobre 2000 remuestreos,
P(mejor) = 1,0. Un 4,7 %, no el 30 % que pedía el ticket, y lejos del objetivo: **2186 ms contra
1430**. La razón está en la medida: los dos nodos comparten la CPU y la memoria de **la misma máquina**,
así que repartir 16 hilos en 8 + 8 no añade cómputo, solo ordena el que ya había. `B1` (prefill/decode)
y `B3` (pipeline) atacan el **reparto de CPU** cuando el cuello medido es la **memoria**, y por eso se
eliminan con esa cifra en el [ADR 0053](../adr/0053-route-b-falsified.md).

### Vía C: el bloqueo cambió de naturaleza

Cuatro prompts dijeron «falta `aarch64-linux-gnu-gcc`». **Era verdad y era el diagnóstico equivocado**:
un compilador C cruzado no exige GCC de Debian. Con **zig 0.17.0** y `cargo-zigbuild`:

```console
$ cargo zigbuild --release --target aarch64-unknown-linux-gnu -p hecate_node
$ head -c 20 target/aarch64-unknown-linux-gnu/release/hecate-node | xxd | head -2
00000000: 7f45 4c46 0201 0100 0000 0000 0000 0000  .ELF............
00000010: 0200 b700 0100 0000 0000 0000 0000 0000  ................
```

`ELF` de 64 bits, `e_machine = 0x00b7` = **AArch64**, 7 247 808 bytes. **`ring` compila cruzado** y la
ruta `C6` (sustituir el proveedor criptográfico) deja de tener sentido: se elimina en el
[ADR 0054](../adr/0054-route-c-nature-changed.md).

Lo que sigue sin existir es la **placa**. QEMU para Windows no trae emulación de usuario para aarch64
(solo `qemu-system-*`, que emula una máquina entera y no ejecuta un binario ELF suelto), así que la vía
C queda donde la regla 15 la deja: **bloqueada en hardware, no en software**.

## 3 · La decisión

| condición de la regla 31 | ¿cumple? |
| --- | :-: |
| 0 huérfanos | **sí** (0 de 151) |
| ≥1 vía con inferencia real o `uname -a` de placa | **no** |

**Se emite `v4.0.1`**, no `v4.1.0`. No es una derrota y no se disfraza:

- el inventario está **cerrado y se puede ejecutar**, que era la deuda real;
- la vía B tiene **su primera cifra con inferencia real** y está falsada con su umbral;
- la vía C **cambió de naturaleza**: el bloqueo de software desapareció y queda solo el de hardware;
- la vía A está cerrada por dos caminos independientes (la frontera de la cascada y la señal previa).

Lo que **no** hay es una vía cumplida, y la regla 31 no permite llamar `v4.1.0` a eso.
