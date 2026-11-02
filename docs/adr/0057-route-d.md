# ADR 0057 — Vía D: disponibilidad real, la única vía que queda abierta

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v4.0.1` → `v4.1.0` o `v4.0.2`
- **Cierra**: la regla 33 del prompt 71 (una sola vía nueva, con nombre y umbral)
- **Medición de partida**: [`prompt71-baseline.md`](../operations/prompt71-baseline.md)

## Contexto

Tres vías abiertas y las tres cerradas:

| vía | qué pedía | cierre |
| --- | --- | --- |
| **A** · enrutado por señal previa | superar a la mejor célula | **cerrada** (ADR 0043, 0047): la señal da AUC 0,7671 y el margen +0,0509 no está en nada previo a la respuesta |
| **B** · paralelismo entre nodos | `p50 ≤ 1430 ms` | **falsada** (ADR 0053): 2186 ms, −4,7 % con dos nodos de la misma máquina |
| **C** · hardware ARM64 | `uname -a` de placa | **bloqueada** (ADR 0054): el binario existe, la placa no |

Abrir «más routing», «más KV cache» o «más cascada» sería repetir lo ya medido, y la Regla 14 lo
prohíbe. Lo que queda por medir sin comprar nada es otra cosa.

## Una premisa del enunciado que hay que corregir

El prompt 71 pide medir `CellFailover`. **No es el mecanismo que actúa en una caída de nodo**, y
comprobarlo con `git grep` importa antes de construir el arnés:

```console
$ git grep -n "CellFailover" -- crates/ | grep -v tests
crates/core/mesh-orchestrator/src/cell_failover.rs:63:pub struct CellFailover {
crates/core/mesh-orchestrator/src/lib.rs:30:pub use cell_failover::{CellFailover, ...};
$ git grep -n "CellFailover" -- crates/core/hecate-node/src/ingress.rs
(0 coincidencias)
```

`CellFailover` opera sobre **células del banco de calidad** —qué modelo contesta cuando otro modelo
del mismo banco no puede, en un volcado estático— y **no está en el camino de una petición**.

Lo que sí está, y es lo que decide el RTO, es otra cosa:

```console
$ git grep -n "reliability: PeerReliability" -- crates/core/hecate-node/src/ingress.rs
1890:            reliability: PeerReliability::new(config.peer_failure_threshold),
$ git grep -n "PEER_FAILURE_THRESHOLD_DEFAULT" -- crates/core/hecate-node/src/ingress.rs
539:pub const PEER_FAILURE_THRESHOLD_DEFAULT: u32 = 3;
547:pub const PEER_DEMOTION_COOLDOWN: Duration = Duration::from_secs(30);
```

**`PeerReliability` es un cortacircuitos por par**: cuenta los fallos y aparta al que no contesta.
Con umbral 3, un par muerto se aparta **después de tres fallos**, y el cliente HTTP del reenvío
**no reintenta** (`ingress.rs:12` lo dice literalmente). Eso fija dónde va a estar el RTO, y es
medible en vez de supuesto.

## Decisión

### La vía D es «seguir respondiendo cuando la célula primaria no está»

- **Nombre**: vía D · disponibilidad real.
- **Objetivo**: `RTO < 2 s`, `MTTR < 5 s` y **pérdida de calidad < 10 %**, los tres a la vez, con
  `llama-server` real (Regla 22).
- **Umbral de éxito**: los tres se cumplen en 40 tareas con una caída del primario.
- **Umbral de falsación**: `RTO ≥ 2 s` **o** `MTTR ≥ 5 s` **o** `pérdida ≥ 10 %`.
- **Coste**: **M** — dos `llama-server`, dos `hecate-node` y un arnés nuevo. Sin hardware nuevo.
- **Riesgo**: **3 de 5** — la caída puede no manifestarse como error de conexión (si el proceso queda
  zombi, el fallo llega por plazo y son 120 s), y la pérdida de calidad depende de qué modelo haga de
  secundario.

### Qué significa cada cifra, sin adornos

| métrica | definición operativa | por qué importa |
| --- | --- | --- |
| **RTO** | ms desde que el primario deja de aceptar conexiones hasta que el **cliente recibe la primera respuesta correcta** del secundario | es lo que percibe quien llama |
| **MTTR** | ms hasta que el secundario atiende **todas** las peticiones, no solo una | un solo acierto puede ser suerte |
| **pérdida** | `(score_primario − score_secundario) / score_primario` con el mismo juez y el mismo banco | la disponibilidad sin calidad es un 200 vacío |

### Qué NO se mide aquí

- **No se mide una segunda máquina.** Los dos nodos comparten CPU y memoria, igual que en la vía B.
  Un RTO medido así es una **cota superior pesimista** del RTO real: en dos máquinas, el fallo de una
  no le quita CPU a la otra. Se declara, no se disfraza.
- **No se mide partición de red.** Es una caída de proceso, que es el caso que el cortacircuitos trata.
- **No se reabren A, B ni C.** La condición de reapertura está al final y depende de cosas que no
  existen hoy.

## Verificación

`scripts/measure-failover.py` arranca dos `llama-server` y dos `hecate-node`, lanza 40 tareas contra
el ingress del primario, **mata el primario a mitad**, sigue lanzando contra el secundario y publica
las tres cifras. El resultado va a `examples/route-d-failover.json` y a
[`route-d-v41.md`](../benchmarks/route-d-v41.md).

La Regla 35 condiciona el release: `v4.1.0` solo si las tres cifras cumplen. Si no, `v4.0.2`.

## Condición de reapertura de A, B y C

Ninguna de las tres se reabre dentro de la vía D. Vuelven si ocurre **una** de estas cosas:

1. **A**: una señal previa con AUC > 0,80 **e IC95 entero por encima**, o un banco ≥ 500 tareas que
   permita decidir entre 0,7671 y 0,80.
2. **B**: dos **máquinas físicas**, no dos procesos de la misma.
3. **C**: `C3` o `C4` comprados y una placa ejecutando el binario de 7 247 808 B.

## Consecuencias

- **Lo que se gana**: una vía que el software puro puede atacar y que **no depende de superar a la
  mejor célula**. Si el organismo sobrevive a la caída de su mejor célula, tiene un valor que ninguna
  célula sola tiene, y eso es una forma de la tesis que aún no se había probado.
- **Lo que se pierde**: nada. Ni A ni B ni C vuelven a medirse.
- **Riesgo asumido**: puede salir que el RTO sea de milisegundos porque el cortacircuitos ya funciona
  y entonces la vía D «cumple» sin que se haya construido nada nuevo. Si sale así, se publica así: un
  cero de trabajo es un resultado, y el arnés que lo demuestra es el trabajo.
