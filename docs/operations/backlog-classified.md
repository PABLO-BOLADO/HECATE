# Prompt 69 · T2 — Clasificación de las 121 filas

> T1 dejó 121 filas con su estado observado. T2 no vuelve a mirar el árbol: **decide qué se hace con
> cada fila**, y el criterio se aplica en un orden fijo para que la decisión no dependa de quién la
> toma.

## 1 · El criterio, y por qué ese orden

Cuatro preguntas, en este orden. La primera que responde, decide.

1. **¿Existe el artefacto?** `git grep` del identificador, `Test-Path` de la ruta. Si no existe, la
   fila es **ELIMINAR**, no «pendiente»: un ticket que pide construir algo que nadie ha empezado, en
   una vía ya cerrada, no es deuda técnica; es ruido con número.
2. **Si existe, ¿se midió contra su umbral?** Con cifra y umbral, y la cifra no lo alcanza, la fila es
   **FALSAR**: se publica el número y se cierra. Sin umbral no hay veredicto, y sin veredicto no hay
   cierre.
3. **¿Depende de algo que esta máquina no tiene?** Compilador cruzado, placa, Docker. Es **BLOQUEADO**,
   y solo se acepta si tiene ADR con condición de reapertura (Regla 19).
4. **Todo lo demás** es **CERRAR**, y entra en el backlog con dueño y fecha.

El orden importa. Preguntar primero «¿importa?» eliminaría todo, porque nada importa hasta que se
mide; preguntar primero «¿existe?» deja fuera lo que existe pero no se midió, que es justo lo que la
Regla 8 persigue.

## 2 · El resultado

| clasificación | filas | ADR que la sostiene |
| --- | ---: | --- |
| **CERRAR** → ya cerrado | 63 | — (evidencia en T1) |
| **FALSAR** → ya falsado | 8 | la cifra, en §5 |
| **ELIMINAR** | 31 | 0048, 0049, 0051 |
| **BLOQUEADO** | 10 | 0046, 0051 |
| **CERRAR** → pendiente | 9 | backlog (11 trabajos) |
| **total** | **121** | |

De las 19 filas abiertas o bloqueadas salen **once trabajos únicos**. Los prompts 67 y 68 volvieron a
abrir el mismo trabajo con otro número: es el motivo por el que 19 filas no son 19 tareas.

## 3 · Los once trabajos que quedan

| trabajo | qué es | filas que lo abren | vía | criterio de cierre |
| --- | --- | --- | :-: | --- |
| `B4` | dos `llama-server` reales, uno por nodo, y medir `p50` | `P67-18` | B | `p50 ≤ 1430 ms` con `/health` de un modelo cargado (Regla 22) |
| `B1` | reparto prefill/decode entre los dos nodos | `P67-15`, `P68-08` | B | el flag existe y `B4` se mide con él |
| `B2` | reparto del batch en round-robin | `P67-16`, `P68-09` | B | 40 tareas por dos nodos con desviación < 5 % del reparto ideal |
| `B3` | pipeline: prefill de i+1 con decode de i | `P67-17`, `P68-10` | B | `p50` menor que `B2` en la misma sesión |
| `B5` | decidir si la vía B justifica comprar placas | `P67-19` | B | decisión escrita con la cifra de `B4` |
| `C1` | `cargo check --target aarch64-unknown-linux-gnu` | `P64-22`, `P67-20`, `P68-14` | C | binario ARM64 **o** error reproducido en el ADR 0046 |
| `C6` | sustituir `ring` por `rustls` | `P68-17` | C | `C1` compila sin `ring`, o ADR con el coste medido |
| `C4` | medir la vía C (`uname -a` de placa) | `P67-25`, `P68-20` | C | `uname -a` + informe de 40 tareas |
| `C3` | perfil en placa | `P67-24`, `P68-16` | C | perfil medido en la placa, no en esta máquina |
| `C2` | QEMU nativo | `P68-15` | C | `uname -a` de aarch64 bajo QEMU + 40 tareas |
| `C5` | laboratorio Docker real | `P64-23`, `P67-14` | — | red creada entre nodos **o** «no se ejecuta» en el ADR 0051 |

## 4 · Los 31 eliminados, y por qué no es una fuga

| ADR | filas | qué se elimina | condición de reapertura |
| --- | ---: | --- | --- |
| **0048** | 15 | papers de eficiencia de inferencia (GAAC, KVTC, EASD, ThinKV, HeteroMosaic, DySCo, Speculative-NCM) y su medición | que exista un `llama-server` que exponga KV cache o logits |
| **0049** | 14 | capacidades que nunca existieron: `CascadaLazy`, `CascadaCache`, `CascadaDiff`, `CascadaPerezosa`, verificación probabilística, batching, early exit, Conformal Alignment, R2-Pareto | que la vía A se reabra con una señal nueva y medida |
| **0051** | 2 | simular hardware con `mesh-net-emulator` | que haya dos máquinas físicas |

Eliminar no es olvidar: cada fila tiene su ADR, con lo que se intentó y cuándo se reabriría (Regla 27).
Lo que se elimina es la **fila**, no el conocimiento: los documentos de investigación siguen en
`docs/research/`.

**Por qué se eliminan ahora y no se dejan abiertos.** Porque una lista que solo crece deja de ser un
plan. Los 31 eliminados no cambian lo que el binario responde ni hoy ni en el próximo release: ninguno
tiene una sola línea de código (son 0 coincidencias en `crates/`, `python/` y `scripts/`). Un ticket
sin código no puede activarse, y la Regla 8 exige activación.

## 5 · Los ocho falsados, con su cifra

| ticket | hipótesis | cifra | dónde |
| --- | --- | --- | --- |
| `P64-11` / `P65-05` | la perplejidad NCM ordena la dificultad | **AUC 0,4991** = azar | `docs/benchmarks/` (medición de dificultad) |
| `P64-26` | nueve capacidades validadas para activar | **4 enviadas, 1 activa** | ADR 0042, P61 |
| `P64-32` | la siguiente versión es `v3.10.0` | se emitió `v3.9.0` | `Cargo.toml`, tag |
| `P65-13` / `P66-06` | híbrido #1: calidad a cambio de coste | la banda contiene 5 de 6 y `qwen2.5-3b` gana en μ **y** en tokens | `docs/benchmarks/hybrid-1-v39.md` |
| `P68-21` | contabilidad incremental cierra el gap de 0,0143 | el criterio compara un incremento con un total: **cumple hasta en 21,5 tokens** | `docs/operations/prompt68-baseline.md` §3 |
| `P68-25` | el estado oculto del prefill predice dónde falla la constante | **AUC 0,7563**, IC95 [0,6605, 0,8449], umbral 0,80 | `examples/hidden-signal.json`, ADR 0047 |

Nota sobre `P68-21`: es el falsado que más importa de este prompt. No se cerró como «casi» ni se
reimplementó para que pasara; se publicó que el criterio no discrimina.

## 6 · Los diez bloqueados son tres causas

| causa | filas | qué falta |
| --- | ---: | --- |
| enlazador `aarch64-linux-gnu-gcc` | 6 | un toolchain cruzado; `rustup target add` ya está hecho y `ring` es la única dependencia C |
| una placa ARM64 | 2 | hardware físico |
| Docker | 2 | el motor no está instalado y el laboratorio no se puede ejecutar |

Diez filas, tres causas, tres condiciones de reapertura en el ADR 0046. Contarlas como diez deudas
distintas es lo que infló el backlog durante cinco prompts.

## 7 · Lo que este ticket cambia en el enunciado

El prompt 69 pedía «cerrar los 118 tickets». Los tickets heredados eran **121**, los resueltos de
verdad **71** (63 cerrados con evidencia y 8 falsados con su cifra), y el trabajo pendiente detrás de
las **19 filas abiertas** son **once trabajos**. Las cifras del enunciado no se redondean en este
documento: se sustituyen por las que salen de la tabla.
