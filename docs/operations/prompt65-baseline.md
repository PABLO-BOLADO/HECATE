# Baseline del prompt 65

> Ticket 1 del prompt 65. Salidas **literales**, no resumidas: el objetivo de este documento es que
> la siguiente sesión pueda comprobar si algo se ha movido sin volver a ejecutar todo.
>
> **Conclusión: el árbol está sano.** `verify.sh` 23/23 en verde y sin cambios pendientes. Lo único
> pendiente son dos documentos nuevos de esta sesión, que son contenido, no código.

- **Fecha:** 2026-11-02
- **Commit:** `8c1122c`

---

## 1 · El repositorio

```console
$ git log --oneline -3
8c1122c (HEAD -> main, origin/main, origin/HEAD) feat(ingress): la cascada conformal entra en el camino de la peticion
510bddf docs(research): la ronda de vanguardia, con 12 papers verificados y 7 descartados
b1a5d88 feat(vision+rules): la vision en el repositorio y las once reglas comprobadas
```

```console
$ git status --porcelain
(vacío antes de escribir este documento)
```

`HEAD == origin/main`, y el tag `v3.9.0-rc1` sigue sobre `fab6014`, cuatro commits atrás. Eso es
**correcto**: no se ha etiquetado nada desde entonces.

## 2 · La verificación

```console
$ bash scripts/verify.sh
[1/23] ruff check · lint del plano de datos
[2/23] ruff format --check · formato de Python
[3/23] mypy · tipado estático de src/hecate
[4/23] pytest · suite del plano de datos (mínimo 70 %)
[5/23] contrato Protobuf · stubs de Python alineados con proto/
[6/23] paridad de cuantización · el fixture coincide con el algoritmo de Python
[7/23] paridad de aceleración · el fixture coincide con el ADR 0001
[8/23] cargo fmt --check · formato de Rust
[9/23] cargo clippy::pedantic · sin avisos no justificados
[10/23] cargo test · suite del plano de control (Rust + Tokio)
[11/23] cargo build --release · binario hecate-node
[12/23] bench · el binario de debug se niega a medir
[13/23] versión · Cargo.toml como fuente única
[14/23] andamiaje · política, visibilidad y recetas
[15/23] métricas · las cifras publicadas coinciden con el recuento
[16/23] git · sin stashes ni cambios invisibles
[17/23] laboratorio Docker · coherencia estática (no se ejecuta)
[18/23] router · la política de reparto no resta
[19/23] bar oficial · el juez activo no puede perder contra la constante
[20/23] documentación · README y docs
[21/23] release · las cifras declaran su procedencia
[22/23] progreso real · el documento coincide con el cálculo
[23/23] reglas · ADR 0040, cero stubs y puertas que no se erosionan
las 12 comprobaciones en verde
TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados
```

**23/23.** El prompt avisaba de que «el output final no se confirmó en la sesión anterior». Se
confirma aquí: estaba en verde, y el paso 23 (las reglas del ADR 0040) también.

Duración: ~20 minutos con `CARGO_TARGET_DIR` caliente. El pytest solo son 8–18 min según caché; no
es una regresión, es el tamaño de la suite.

## 3 · Las cifras

```console
$ python scripts/compute-progress.py --quiet
PORCENTAJE: 37.56
```

| cifra | valor | el prompt decía |
| --- | ---: | ---: |
| versión | `3.9.0-rc1` | `v3.9.0-rc1` ✓ |
| tests de Rust definidos | **1293** | 1293 ✓ |
| tests de Rust por omisión | 1287 | — |
| tests de Python | **776** | 776 ✓ |
| documentos | **240** | 240 ✓ | | ADR | **39** | 39 ✓ |
| pasos de verificación | **23** | 23 ✓ |
| crates del plano de control | 10 | — |
| progreso real | **37,56 %** | 37,56 % ✓ |

Las seis cifras del prompt son correctas. Es la primera vez en cuatro prompts que el estado de
partida que declara el enunciado coincide con el medido, y merece decirse.

## 4 · Las capacidades: lo que hay de verdad

El prompt afirma «2 activas, 5 existen sin activar, 1 solo en comentarios, 3 no existen». Medido en
la sesión anterior (informe 14, §9) y reconfirmado aquí:

| capacidad | ¿existe? | ¿en el camino? |
| --- | --- | --- |
| juez por embeddings | **sí** | **sí** — `ingress.rs`, `EmbeddingJudgeClient::perezoso` |
| cascada conformal | **sí, desde `v3.6.2`** | **sí, desde el ticket 7 del prompt 64** |
| ODAR (`mu − λσ`) | **sí** | **sí** — ver [`odar-ts-v39.md`](../benchmarks/odar-ts-v39.md) |
| exploración ε-greedy + generador con semilla | **sí** | parcial: `PoliticaDeExploracion` existe |
| NCM federada | sí (12 ficheros) | no |
| tokenizer | sí (11 ficheros) | sí en `subword.py`, no medido en `ingress` |
| isotónica | sí (7 ficheros) | conectada a la cascada |
| speculative | sí (3 ficheros) | no |
| Consensus-Multi-Judge | **solo en comentarios** | no |
| Self-Healing · R2-Pareto · Privacy-Routing | **no existen** | — |

La fila que importa es la tercera: **ODAR ya está activo**, y el ticket 3 del prompt 65 lo trata como
si estuviera apagado. Se documenta con la cadena completa de llamadas en
[`odar-ts-v39.md`](../benchmarks/odar-ts-v39.md) §3.

## 5 · Lo que esta sesión añade al baseline

Tres documentos, ninguno toca código de producción:

| documento | qué es |
| --- | --- |
| [`docs/research/16-deep-research-2024-2025.md`](../research/16-deep-research-2024-2025.md) | 20 papers verificados contra arXiv, con tres colisiones de nombre detectadas |
| [`docs/benchmarks/odar-ts-v39.md`](../benchmarks/odar-ts-v39.md) | el hallazgo de que ODAR ya está en producción y lo que falta es Thompson Sampling |
| este fichero | las salidas literales del baseline |

Después de añadirlos, `count-tests.sh` da `docs_count` = **243** (240 + 3) y la cadena de métricas
propaga el cambio antes del commit, como siempre. Las cifras de la §3 son las del commit `8c1122c`;
las de después de este commit llevan un documento más, y ninguna otra.

## 6 · Lo que el baseline NO dice

- **No dice que el software esté al 50 %.** Dice 37,56 %, y el 35 % del peso que falta es hardware
  al 0 %. Activar cuatro capacidades mueve la Fase 1 (50 % del peso), no la Fase 2.
- **No dice que el organismo supere a la célula.** Empata (0,5645 contra 0,5645) y el margen
  disponible es **+0,0509**, no +0,1513.
- **No dice que `verify.sh` tarde 20 minutos siempre.** Con `CARGO_TARGET_DIR` frío puede tardar 40.
  El prompt 65 sugiere que la verificación debe ser rápida; no lo es, y no es un defecto nuevo.
