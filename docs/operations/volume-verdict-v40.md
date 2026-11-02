# Veredicto de volumen — `v4.0.0`: el backlog baja de 121 tickets a 11 trabajos

> Ticket 30 del prompt 69 y verificación de la Regla 28. Es el documento con el que se emite la
> versión: qué queda abierto, con dueño y fecha, y qué se cerró, falsó o eliminó con ADR.
>
> **El release no dice que el proyecto esté más cerca de la `v5.0`.** Dice que por primera vez sabe
> cuánto le falta sin contarlo dos veces.

## 1 · La tabla de la decisión

| condición de la Regla 28 | medida | ¿cumple? |
| --- | --- | :-: |
| backlog ≤ 15 abiertos | **11** en [`backlog.md`](backlog.md) | **sí** |
| cada abierto con dueño y fecha | 11 de 11 (comprobado por el paso 24) | **sí** |
| los demás cerrados, falsados o eliminados con ADR | 63 + 8 + 31 = **102** de 121 | **sí** |
| vía A, B o C cumplida | **ninguna** | no (y no se exige, Regla 28) |

## 2 · Los once abiertos

| id | trabajo | dueño | deadline | cierra con |
| --- | --- | --- | --- | --- |
| `B4` | dos `llama-server` reales, uno por nodo | `main.rs` | 2026-W47 | `p50 ≤ 1430 ms` con modelo cargado |
| `B1` | reparto prefill/decode | `partition.rs` | 2026-W48 | el flag existe y `B4` se mide con él |
| `B2` | batch en round-robin | `mesh-orchestrator/src/lib.rs` | 2026-W49 | 40 tareas con desviación < 5 % |
| `B3` | pipeline prefill/decode | `ingress.rs` | 2026-W50 | `p50` menor que `B2` |
| `B5` | ¿justifica comprar placas? | `hardware-acquisition-v40.md` | 2026-W51 | decisión escrita con la cifra de `B4` |
| `C1` | `cargo check --target aarch64` | `build-aarch64.sh` | 2026-W47 | binario ARM64 o el error en 0046 |
| `C6` | `ring` → `rustls` | `mesh-worker-net/Cargo.toml` | 2026-W48 | `C1` compila sin `ring` |
| `C4` | medir la vía C | `deploy-radxa-jetson.md` | 2026-W52 | `uname -a` + 40 tareas |
| `C3` | perfil en placa | `deploy-radxa-jetson.md` | 2026-W52 | perfil de la placa |
| `C2` | QEMU nativo | `build-aarch64.sh` | 2026-W51 | `uname -a` aarch64 bajo QEMU |
| `C5` | laboratorio Docker real | `check_docker_lab.py` | 2026-W52 | red entre nodos + `test-failover.sh` |

## 3 · Los 102 que dejan de estar abiertos

### Cerrados con evidencia (63)

Los 121 tickets están uno a uno en [`backlog-p64-p68.md`](backlog-p64-p68.md) con su evidencia. Los
que se cerraron en **este** prompt:

| ticket | qué se hizo | artefacto |
| --- | --- | --- |
| T1, T2, T3 | inventario, clasificación y backlog | `backlog-p64-p68.md`, `backlog-classified.md`, `backlog.md` |
| T9 | Thompson Sampling medida | fila de bandido en `metrica_27_tesis`, `thompson-vs-odar.md` |
| T12 | `metrica_29` publicada | `metrica-29-final.md` |
| T20, T21 | `ring` con el error reproducido | ADR 0046 |
| T26, T27 | backlog y su puerta | `backlog.md`, paso 24 |
| T28 | decisión del release | ADR 0052 |

### Falsados con cifra (8)

| hipótesis | cifra |
| --- | --- |
| la perplejidad NCM ordena la dificultad | AUC 0,4991 |
| nueve capacidades validadas para activar | 4 enviadas, 1 activa |
| la siguiente versión era `v3.10.0` | se emitió `v3.9.0` |
| híbrido #1: calidad a cambio de coste | la banda contiene 5 de 6 y `qwen2.5-3b` gana en μ **y** tokens |
| la contabilidad incremental cierra el gap de 0,0143 | el criterio cumple hasta en 21,5 tokens |
| **Thompson Sampling bate a ODAR** | **0,4789 frente a 0,5645, +39,2 % de tokens** |
| **el estado oculto predice dónde falla la constante (AUC > 0,80)** | **0,7563, IC95 [0,6605, 0,8449]** |

### Eliminados con ADR (31)

15 papers (ADR 0048), 14 capacidades inexistentes (ADR 0049) y 2 de simulación de hardware (ADR 0051).
Cada fila del inventario cita su ADR, y el paso 24 falla si alguna no lo hace o si el ADR no existe.

## 4 · Las tres vías, sin adorno

| vía | objetivo | medido | veredicto |
| --- | --- | --- | --- |
| **A** · eficiencia | 0,6009 con ≤ 14,8 tokens | 0,6009 con **21,5**; señal oculta AUC **0,7563** | **cerrada** |
| **B** · paralelismo | `p50 ≤ 1430 ms` con dos nodos | overhead **+0,5 ms**, **sin inferencia real** | **abierta**, con `B4` como entrada |
| **C** · hardware | `uname -a` de dos placas | **0 %**: nunca se compiló ARM64 | **bloqueada** en un compilador C |

## 5 · El porcentaje

**36,56 %**, el mismo que en la `v3.9.1`, y la razón importa:

> **El porcentaje no mide el backlog; mide el producto.** Lo que se ha cerrado en este prompt no era
> trabajo hecho, era trabajo **no hecho**: cerrar un ticket como falsado o eliminado no sube ninguna
> capacidad. Y no baja nada porque no había ningún ítem contando esas vías como «casi».
>
> Es la primera vez en cinco prompts que el número **no se mueve**, y es la lectura correcta: lo que
> cambió no es cuánto sabe hacer HECATE, es cuánto sabe el proyecto sobre lo que le falta.

Sube lo que sí es una capacidad nueva del **método**, y no está en el porcentaje porque el porcentaje
mide producto: **un backlog con límite y una puerta que lo comprueba**.

## 6 · Lo que este veredicto no dice

- No dice que la `v4.0.0` sea mejor que la `v3.9.1` en nada medible. Es la misma barra, con la deuda
  ordenada.
- No dice que las vías estén cerca. La A se cierra, la B no se ha medido con inferencia y a la C le
  falta un compilador o una placa.
- No dice que el backlog no vaya a crecer. Dice que si crece por encima de quince, **el push se para**.
  Es la única promesa que un documento puede cumplir sin que nadie la vigile a mano.
