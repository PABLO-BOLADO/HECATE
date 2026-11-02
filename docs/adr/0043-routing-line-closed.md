# ADR 0043 — La línea de enrutado se cierra

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.0-rc2` → `v4.x`
- **Cierra**: la línea abierta en la `v3.6.0` con la política `Utility` (ADR 0026)
- **Falsación original**: [ADR 0042](0042-thesis-v39.md)
- **Instrumento**: `metrica_27_tesis` (la falsación) y `metrica_28_hibridos` (la cascada que sobrevive)

## Contexto

Seis releases (`v3.6.0` → `v3.9.0-rc2`) intentando que el organismo eligiera mejor célula que una
constante. Cinco políticas, cuatro jueces, dos cascadas. La medición del prompt 66 dio el número:

| fila | score | tokens | desvíos de la constante |
| --- | ---: | ---: | ---: |
| constante | 0,5645 | 11,8 | 0 |
| `ODAR` (la que corre en producción) | 0,5645 | 11,8 | **0** |
| `utility_matching` (la de referencia) | 0,5282 | 15,5 | 60 |
| oráculo | 0,6154 | 16,5 | 75 |

`ODAR` **no elige distinto en ninguna de las 140 tareas**. Ordena por `mu − λσ`, y esa cifra es una
propiedad del par, no de la tarea: con un volcado estático no puede cambiar de candidata. Su score no
es «parecido» al de la constante: es idéntico hasta el último decimal, porque es la misma célula.

`utility_matching` sí discrimina, y pierde **6,4 %** pagando **32 %** más tokens. El perfil de
requisitos mide *parecido a la tarea*, no *probabilidad de acertar la tarea*, y la distancia entre
esas dos cosas es exactamente lo que la tabla mide.

Y el margen no es pequeño: **+0,0509**, con las cinco células no constantes ganando **74 de las 140**
tareas. No es un tejido sin diversidad. Es una señal que no existe antes de responder.

## Decisión

**La línea de enrutado por señal previa a la respuesta se cierra.** No se abren tickets de routing en
`v4.x`.

### Lo que se cierra definitivamente

| mecanismo | por qué |
| --- | --- |
| `ODAR` / `mu − λσ` como criterio de elección | no discrimina por tarea: 0 desvíos en 140 |
| `utility_matching` / `PoliticaDeReparto::Utilidad` | pierde 6,4 % pagando 32 % más tokens |
| routing por longitud de la consulta | es el perfil con otro nombre |
| routing por perplejidad de la NCM | **AUC 0,4991** sobre dónde falla la constante: azar |
| Thompson Sampling como mejora | implementado y correcto, **sin efecto medido sobre el score** |

### Lo que sigue abierto

| línea | estado | por qué |
| --- | --- | --- |
| **cascada con verificación** | **viva: 0,6009** (+71 % del margen) | usa una señal que llega **después** de generar, y ésa sí discrimina (AUC 0,767) |
| **paralelismo real** | sin medir | pide dos nodos; no depende de código |
| **redundancia y failover** | parcial | `metrica_2ter` con failover |
| **hardware** | 0 % | bloqueo declarado, no decisión (regla 10) |

La distinción entre las dos primeras filas es la lección del prompt 66 y merece una frase: un router
necesita una señal **antes** de la respuesta, y la única que este repositorio midió fue azar. Una
cascada paga una respuesta barata y usa **su** confianza, que sí discrimina. **No se cerró «elegir
mejor»: se cerró «elegir sin haber generado nada».**

## Condición de reapertura

Este ADR se reabre —y sólo entonces— si aparece **una señal por tarea disponible antes de responder**
que no sea ninguna de las tres falsadas. En concreto, basta con una de estas tres:

1. **Una célula que no sea la constante deje de estar dominada** en las tres dimensiones a la vez. Hoy
   `qwen2.5-3b` es la mejor en `mu` (0,5645), la más barata (11,8 tokens) y la que más tareas gana
   como oráculo (66 de 140). Mientras eso siga así, **no hay compensación que una política pueda
   explotar** — lo midió `metrica_28_hibridos`, híbrido 1.
2. **Un banco con más de 140 tareas** donde el margen del oráculo supere el doble del actual, o donde
   el reparto de victorias deje de tener una célula dominante.
3. **Una señal nueva por tarea medida con AUC > 0,60** antes de generar. Las candidatas se declaran
   falsables con esa vara, y `perplejidad_ncm` ya cayó con 0,4991.

Un ticket de `v4.x` que toque `mesh-router` sin citar este ADR y su condición se rechaza.

## Por qué NO se pone `#[deprecated]` en `PoliticaDeReparto`

El prompt 67 pedía una marca `#[deprecated]` con nota al ADR. **No se aplica, y la razón está medida,
no argumentada.** El gate de lints del proyecto invoca:

```bash
cargo clippy --workspace --all-targets --locked -- -D warnings -W clippy::pedantic …
```

Y `-D warnings` **implica `-D deprecated`**. Comprobado con el compilador:

```console
$ rustc --edition 2021 -D warnings lib.rs
error: use of deprecated enum `P`: cerrado por ADR 0043
 --> lib.rs:4:17
  |
  = note: `-D deprecated` implied by `-D warnings`
  = help: to override `-D warnings` add `#[allow(deprecated)]`
```

`PoliticaDeReparto` se usa en **122 sitios** de 9 ficheros, incluidos el arnés de medición
(`four_metrics.rs`, 37 usos) y los tests que **documentan la falsación**. Marcar el tipo obligaría a:

- poner `#[allow(deprecated)]` en ~122 sitios, o en cada módulo contenedor;
- y con ello **desactivar el lint que la marca pretendía activar**. Un `#[allow]` global convierte la
  deprecación en un comentario con sintaxis de atributo.

Además, la regla del proyecto es que **ningún `#[allow]` va sin razón escrita** (`just pedantic`
comprueba que la lista es exactamente la de `Cargo.toml`). Añadir 122 allow por una marca ornamental
es el caso exacto que esa regla prohíbe.

### Lo que se aplica en su lugar, y es más fuerte

Una deprecación avisa al que escribe código nuevo. Lo que hace falta es algo que **falle** cuando
alguien reabra la línea. Dos cosas:

1. **`#[doc(alias = "adr_0043_routing_cerrado")]`** en `PoliticaDeReparto`, para que quien busque el
   ADR lo encuentre desde el tipo. Sin coste en el gate.
2. **Un test que falla si aparece una tercera política**: `mesh_router::expert_profile::pruebas::no_hay_una_tercera_politica_de_reparto`.
   Cuenta las variantes y exige dos. Una deprecación no impide añadir la octava política; un test que
   cuenta sí.

El segundo es el que cumple la Regla 7 («no se añade un router nuevo»): antes era una convención
escrita en un prompt, ahora es una aserción que rompe la build.

## Consecuencias

1. **`crates/core/mesh-router/` sigue existiendo** como infraestructura —cascada conformal, config
   isotónica, coste de ruta, `BayesianPeerEstimator` para el failover—. Un ticket de `v4.x` no lo
   modifica para añadir criterios de elección.
2. **El gate de la Regla 13 cambia de métrica.** La del release es `metrica_28_hibridos`, no
   `metrica_27_tesis`: la segunda mide lo que se cerró, la primera lo que se sigue.
3. **Los papers de routing quedan cerrados** en el índice maestro
   (`docs/research/21-papers-master-index.md`): FrugalGPT y AutoMix **sólo** por su parte de
   verificación en cascada, que ya está implementada en el arnés; RouteLLM, Zooter, Hybrid LLM,
   GraphRouter y RouterBench, cerrados.
4. **La `v4.0.0` no puede ser un release de routing.** Según la Regla 17, se emite si la cascada baja
   de 14,8 tokens manteniendo 0,6009, o si dos nodos miden, o si hay dos placas. Ninguna de las tres
   es un router.

## Alternativas descartadas

| alternativa | por qué no |
| --- | --- |
| Seguir probando políticas «por si esta vez sale distinto» | La Regla 14 lo prohíbe y este ADR lo hace cumplir: re-medir sin reabrir es gastar sesiones sin aprender |
| Marcar el tipo `#[deprecated]` | Rompe el gate en 122 sitios y se anula a sí misma con los `#[allow]` necesarios |
| Borrar `mesh-router` | La cascada, la isotónica y el coste de ruta viven ahí y siguen en uso |
| Cerrar también la cascada | Es lo único que batió a la constante en seis releases; la Regla 16 la protege |

## Cómo se verifica

```bash
cargo test -p mesh_router --lib no_hay_una_tercera_politica_de_reparto
cargo test -p hecate_node --test four_metrics metrica_27_tesis   # la falsación sigue en pie
cargo test -p hecate_node --test four_metrics metrica_28_hibridos # la cascada sigue viva
```
