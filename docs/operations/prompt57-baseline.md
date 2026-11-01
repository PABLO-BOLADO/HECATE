# Baseline del prompt 57 — el estado antes de tocar nada

> Ticket 1, 2 y 3 del prompt 57. **No se construye nada en esta fase**; se comprueba que
> el suelo sobre el que se va a construir no es arena.

## Ticket 1 · estado físico del repo

```text
$ git log --oneline -3
04be4f7 (HEAD -> main, origin/main, origin/HEAD) chore: fijar el manifiesto del corpus tras los documentos nuevos
8fb8c73 feat(quality): medir el sesgo de longitud del juez (fase B, ADR 0033)
6b034a9 docs(research): recrear el inventario tecnologico y la matriz de prioridad

$ git status --porcelain
(sin salida)

$ git rev-parse HEAD ; git rev-parse origin/main
04be4f744958b7795a47318d022c32971d4e348a
04be4f744958b7795a47318d022c32971d4e348a
```

**Árbol limpio, `HEAD == origin/main`.** No hay ficheros en estado `AD` de otra sesión.

### Las cifras del prompt, contrastadas

```text
$ bash scripts/count-tests.sh
  version               3.7.0
  next_version          3.8.0
  rust_tests            1218
  rust_tests_ignored    6
  rust_tests_run        1212
  python_tests          596
  verify_steps          19
  verify_steps_no_rust  13
  docs_count            182
  adr_count             34
  control_plane_crates  10
  quality_bench_tasks   140
```

| Cifra | El prompt dice | Real en `04be4f7` | Veredicto |
| --- | ---: | ---: | --- |
| `rust_tests` | 1219 | **1218** | **falso** (off by one) |
| `python_tests` | 596 | 596 | correcto |
| `docs_count` | 178 | **182** | **falso** (off by four) |
| `adr_count` | 34 | 34 | correcto |
| `verify_steps` | 19 | 19 | correcto |

Ninguna de las dos discrepancias bloquea el trabajo, y las dos tienen la misma causa: el prompt
se escribió con las cifras de un estado **anterior** a los commits de la fase C.

- Los **182 documentos** son los 8 que añadió el prompt 56 (`12-technology-inventory.md`,
  `13-priority-matrix.md`, `logit-access.md`, `kv-access.md`, `logit-kv-integration.md`,
  `mla-fp8.md`, `judge-length-bias.md`, `0033-judge-length-bias.md`) sobre los 174 previos.
  El prompt cita 178, que es el número **intermedio**, no el final.
- El **1218 frente a 1219** no tiene explicación aritmética: en `04be4f7` hay 1218. Se
  registra tal cual en vez de inventar una causa.

**Corrección aplicada:** las cifras que usa este prompt son las reales de esta tabla.

### Las puertas

```text
$ python scripts/check_metrics.py
Cifras alineadas en STATUS, README, CITATION, CHANGELOG y roadmap.

$ python scripts/check_versions.py
Versión alineada en Cargo.toml, pyproject, CHANGELOG, CITATION, metrics y README: 3.7.0

$ bash scripts/verify.sh
TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados
la rama puede publicarse (hook pre-push satisfecho)
```

**19/19 pasos.** La versión publicada es `3.7.0` y la siguiente declarada es `3.8.0`, que es
coherente con que la v3.8.0 se cancelara sin emitir tag.

## Ticket 2 · el sesgo del juez sigue vivo

```text
$ cargo test -p mesh_quality --test judge_length_bias -- --nocapture

la misma respuesta, rellenada con paja, sube en 140 de 140 tareas
subida media: 0.5191
test rellenar_la_referencia_con_paja_sube_la_nota ... ok

tareas evaluadas: 140
el loro gana en: 140
empates: 0
margen medio a favor del loro: 0.9547
peores casos (margen, id): [(0.998, "m01"), (0.998, "m05"), (0.998, "m15"), (0.998, "m16"), (0.998, "r03")]
test el_loro_que_repite_el_enunciado_gana_a_la_referencia ... ok

Pearson(longitud, nota) = 0.9527 sobre 560 respuestas
R² = 0.9076
test la_longitud_explica_la_nota_mejor_que_nada ... ok

test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out
```

**Coincide dígito a dígito con el ADR 0033**: 140/140, margen 0,9547, subida media 0,5191,
`R² = 0,9076`. El juez no se ha tocado por accidente. **El punto de partida del prompt 57 es
exactamente el que el prompt 57 describe.**

## Ticket 3 · `transformers` y el corpus

```text
$ .venv/Scripts/python.exe -m pytest tests/python/test_model_access.py -q
7 passed in 8.42s

$ recuento del split
{'train': 151, 'validacion': 19, 'test': 13}
```

**El conjunto de `test` sigue en 13 documentos.** Los 8 documentos que añadió el prompt 56
cayeron todos en `train` (143 → 151), y el cubo depende de `sha256(ruta)`, así que añadir un
fichero no mueve a los demás.

**Consecuencia:** el **2,666 bits/byte** del `NcmEntropyCoder` (frente a bz2 3,467 = +23,1 %)
sigue medido sobre el mismo conjunto de prueba **en el momento de este baseline**. **No hay que
re-medirlo en la fase 0.**

> **Aviso añadido al cerrar el prompt 57.** Este baseline era cierto cuando se escribió: en `04be4f7`,
> `test` tenía 13 documentos. Al añadir los documentos de este prompt, el conjunto pasó a **16** y la
> cifra se re-midió dos veces: **2,720 bits/byte**, +22,2 % sobre bz2. Ver
> `docs/benchmarks/ncm-entropy.md`, que documenta la deriva como problema estructural.
>
> **Cierre definitivo (prompt 58, ticket 1).** La deriva ya no puede repetirse: el conjunto de test
> está congelado en `examples/ncm-test-manifest.txt` y un documento nuevo cae siempre en `train`.
> Las cifras de este documento son historia; la vigente y comparable es la del manifiesto.

## Lo que este baseline no comprueba

No comprueba que el juez viejo sea *malo en abstracto*. Comprueba que **premia la longitud**,
que es lo que el ADR 0033 mide y lo que la Fase 1 tiene que arreglar. Un juez puede premiar la
longitud y aun así ser el mejor disponible; lo que no puede es servir para decidir si una
política basada en contenido mejora a la constante.

Esa distinción es todo el prompt.
