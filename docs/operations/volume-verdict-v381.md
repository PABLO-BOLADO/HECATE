# Veredicto de volumen de la v3.8.1: cuatro enviadas, una activa

> Ticket 6 del prompt 61, y el cierre de la Fase 0. La release se sostiene, pero no con la frase que
> el prompt esperaba poder publicar.

## Que se publica

`v3.8.1`. La Fase 0 del prompt 61, completa: **seis tickets, seis commits**, y las cuatro capacidades
validadas que llevaban prompts midiendose sin llegar a produccion ya estan en `main`.

| # | ticket | commit | que llego a produccion |
| --- | --- | --- | --- |
| 1 | NCM federada | `9bae398` | `crates/core/mesh-worker-net/src/ncm_federated.rs` + cabecera en `HopHeader` |
| 2 | tokenizador guiado | `9db6be3` | `python/hecate/ncm_tokenizer/subword.py` |
| 3 | referencia en ingress | `f225c11` | `crates/core/hecate-node/src/ingress.rs` |
| 4 | juez por embeddings | `b17fa37` | `crates/core/mesh-quality/src/embedding_judge_rpc.rs` |
| 5 | A/B de las cuatro | este commit | `docs/benchmarks/ab-validated-v381.md` |
| 6 | release | este commit | `docs/operations/volume-verdict-v381.md` |

## Lo que hay que decir, y no es lo que el prompt esperaba

El criterio del prompt para `v3.8.1` era: «Fase 0 completa (6 tickets enviando 4 capacidades)». Las
cuatro estan enviadas. Pero el A/B del ticket 5 destapo que **solo una de las cuatro puede cambiar la
respuesta a una peticion**, y eso hay que ponerlo donde se lea:

| capacidad | en el camino de la peticion | efecto medido |
| --- | --- | --- |
| NCM federada | **no** | ninguno — ningun `PeerPool` invoca el codec |
| tokenizador guiado | **no** | ninguno — solo lo usa `scripts/measure-ncm-code-tokenizer.py` |
| referencia en `ingress` | **si** | **−0,68 puntos** de nota, 9 desvios de 140 tareas |
| juez por embeddings | **no** | ninguno — cero construcciones fuera de su fichero |

La frase honesta es **«4/4 enviadas, 1/4 activas»**. No «4/4 integradas».

Esto **no incumple la regla de envio** del prompt —los cuatro commits tocan `crates/` y
`python/hecate/`, ninguno es documentacion ni medicion— pero si obliga a matizar la afirmacion. Un
envio que no cambia el comportamiento es un envio, y no es una integracion.

### Por que no se cancela la release

El criterio de detencion del ticket 5 era «si 2 o mas degradan, cancelar». Hay **cero**
degradaciones fuera de criterio y **una** capacidad medible, que pierde 0,68 puntos sobre un margen
admitido de 1. No se cumple la condicion de cancelacion.

Pero conviene no confundir dos cosas: no cancelar **no es** aprobar. La release sale porque el
trabajo que promete —enviar a produccion lo que estaba medido— esta hecho y verificado; sale con la
etiqueta correcta, no con la etiqueta halagadora.

## Verificacion

- `scripts/verify.sh` **20/20**, exit 0. Incluye `cargo test --workspace` entero.
- **1283 tests de Rust** definidos, 1277 ejecutados, 6 ignorados. **762 de Python**, cobertura
  **94,00 %** sobre un minimo del 70 %.
- **226 documentos**, **38 ADR**, 10 crates de plano de control.
- `scripts/check_versions.py` y `scripts/check_metrics.py` en verde: la version se declara una sola
  vez, en `Cargo.toml`, y `next_version` sigue siendo `3.9.0` (el incremento de menor de `3.8.1`).

### El defecto de instrumento que casi cuela

`bash scripts/count-tests.sh` **ejecutado desde PowerShell no corre**: `bash` resuelve al stub de
WindowsApps, que responde «Subsistema de Linux sin distribuciones» y **sale con codigo 1 sin
actualizar nada**. Las cifras se quedan viejas y `verify.sh` falla en el paso de metricas con una
deriva que parece de otro sitio. Hay que invocarlo con el `bash` de Git.

Segundo defecto, mas caro: un sidecar Python que carga `torch` con todos los nucleos **hace fallar
tests ajenos que miden el reloj**. Los de emulacion de red pasaron de 24 s y 39/40 entregas a **872 s
y 29/40**. No era un test inestable: era contencion de CPU provocada por codigo de este mismo prompt.
El limite de hilos lo arreglo, y resulto ademas mas rapido.

## Condicion de reapertura

Cablear **cualquiera** de las tres capacidades inertes al camino de la peticion y volver a correr
`metrica_21`. Candidatas por orden de coste:

1. **El juez por embeddings** — sustituir `MockEvaluator` en `ingress.rs:1639` por
   `EmbeddingJudgeClient`. Es un cambio de una linea mas el arranque del sidecar, y el cliente ya
   trae la caida limpia a `ReferenceEvaluator`.
2. **El codec federado** — que `PeerPool` decida cuando usarlo. Necesita medir el ahorro real de
   cable contra el coste de codificar, que no se ha hecho.
3. **El tokenizador guiado** — es el mas lejano: su consumidor natural es el plano de datos, que hoy
   no pide grupos de tokens a nadie.

La primera es la que mas informacion daria por unidad de trabajo, y la que el propio documento del
ticket 4 marcaba como siguiente paso.
