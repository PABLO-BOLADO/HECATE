# `k = 1` frente a `k = 3`: lo que compra reclutar especialistas, y lo que no

- **Fecha:** 2026-10-29 · **Versión:** 3.2.0 (medición) · 3.3.0 (el crate)
- **Código:** `crates/core/mesh-quality/src/benchmark_quality.rs`, módulo de tests
  (`k = 1 frente a k > 1`). En la `v3.2.0` vivía en `hecate-node/src/benchmark_quality.rs`; la
  sección final cuenta por qué y qué cambió.
- **Banco:** las 100 tareas de [`quality.md`](quality.md), juez `TaskSetEvaluator`

## El experimento

Tres especialistas. Cada uno contesta **la referencia exacta** en su categoría y una respuesta de
relleno con forma de respuesta en las otras cuatro. Cubren matemáticas, código y conocimiento:
creatividad y razonamiento se quedan sin especialista a propósito, porque un enjambre real tampoco
cubre todo.

El relleno se mide en dos escenarios, y la diferencia entre ellos es el resultado:

- **Distinto** — cada especialista redacta su relleno con sus palabras. Tres textos distintos.
- **Compartido** — los tres devuelven la misma plantilla cuando no saben. Es lo que pasa cuando el
  relleno sale de un texto común, que es el caso normal en producción.

## Resultados

Media de la puntuación del juez sobre las 100 tareas:

| Estrategia | Relleno distinto | Relleno compartido |
| --- | --- | --- |
| `k = 1` (un nodo, sin agregación) | **0,2522** | 0,2522 |
| `k = 3` `--skill-aggregate quality` | **0,6515** | **0,6467** |
| `k = 3` `--skill-aggregate vote` | 0,2522 | **0,0476** |

Diferencia frente a `k = 1`:

| Estrategia | Distinto | Compartido |
| --- | --- | --- |
| `k = 3` calidad | **+0,3993** (×2,58) | **+0,3945** (×2,56) |
| `k = 3` voto | 0,0000 | **−0,2046** (×0,19) |

## Qué dicen los números

### 1. Reclutar especialistas sirve, si el que elige mira la respuesta

`quality` casi **triplica** la puntuación media. El motivo es directo: con tres candidatas y un
juez que las puntúa, la probabilidad de que la buena esté entre ellas es alta, y el juez la
encuentra aunque los otros dos contesten exactamente lo mismo. Ese último detalle importa: en el
escenario compartido dos de tres candidatas son idénticas y `quality` sigue ganando, porque no
vota, puntúa.

El techo de 0,65 y no 1,0 tiene una explicación que no es del agregador: **dos de las cinco
categorías no tienen especialista**. En esas 40 tareas los tres contestan relleno y no hay nada
que elegir. Es el resultado honesto de un enjambre que no cubre el dominio.

### 2. El voto no compra nada cuando los especialistas discrepan

0,2522 frente a 0,2522: **exactamente igual**. No es una coincidencia, es aritmética. La regla del
voto (`ingress.rs:2832`) agrupa por texto normalizado y, en empate, gana el que apareció antes. Con
tres textos distintos hay tres grupos de un voto, hay empate, y gana el primero. **Votar entre
especialistas que discrepan es quedarse con el primero, con tres veces el cómputo.**

### 3. `k = 1` gana al voto cuando el relleno se comparte

Aquí está el caso que el ticket pedía documentar sin adornos. 0,0476 frente a 0,2522: **el voto
pierde un 81 % contra no agregar nada**.

La razón es la misma aritmética vista al revés. Si dos especialistas torpes devuelven la misma
plantilla, forman una mayoría de dos contra el especialista que sí sabía. El voto elige la
plantilla y tira la respuesta correcta. **La mayoría de un enjambre no es la mayoría de una
población informada: es la mayoría de los que comparten la misma laguna.**

Este es el resultado que justifica que `vote` **no** sea la agregación por omisión, y que necesite una
razón para encenderse.

**Pero la omisión no es `quality`, es `first`, y la `v3.4.0` lo revisó y lo dejó así.** El ticket 8
de esa versión pedía cambiar la omisión «de `vote` a `quality`»; la premisa era falsa —nunca fue
`vote`— y la salida no fue cambiar nada, sino dejar escrito por qué:

| Agregación | Latencia | Qué pide además | ¿Omisión? |
| --- | --- | --- | --- |
| `first` | la del **más rápido** de los `k` | nada | **sí** |
| `longest` | la del **más lento** | nada | no |
| `quality` | la del **más lento** | nada (puntúa por dentro; `--evaluate-quality` sólo publica la nota en el JSON) | no |
| `vote` | la del **más lento** | nada | no |

Dos razones, y la primera es la que decide:

1. **`quality` cuesta la latencia del más lento.** Ponerla por omisión cambiaría el contrato de
   latencia del producto sin que el operador lo pida. En una carrera con un especialista lento, se
   espera al lento **siempre**.
2. **El juez es un heurístico con pesos no calibrados.** Una omisión que elige por un número no
   validado se lee como una garantía de calidad que nadie ha medido.

Quien quiera elegir por puntuación lo pide: `--skill-aggregate quality`, y si además quiere ver la
nota en la respuesta, `--evaluate-quality`. Entonces sabe lo que paga. Lo que no se hace es
decidirlo por él.

## Cómo se reproduce

```bash
cargo test -p hecate_node --bin hecate-node benchmark_quality::tests -- --nocapture
```

Imprime la tabla en cada ejecución. El experimento es determinista: no hay aleatoriedad en ninguna
parte.

## Qué **no** demuestra

1. **No es una medición de modelos reales.** Un especialista que devuelve la referencia exacta en
   su categoría es un techo, no un modelo. Un especialista real acierta a veces y se equivoca a
   veces, y con él `quality` mejoraría menos que 0,3993. La cifra es una **cota superior** y se
   presenta como tal.

2. **No mide el coste.** `k = 3` paga tres veces el cómputo y, con `Longest`, `Vote` o `Quality`, la
   latencia del **más lento**. El documento da puntos de puntuación, no puntos por segundo. Cruzar
   esto con [`quality.md`](quality.md) y con `docs/benchmarks/final.md` es trabajo que sigue
   pendiente.

3. **No ejercita el ingress.** La regla del voto se reproduce en quince líneas dentro del módulo de
   tests porque `Ingress::agregar_por_voto` es un método privado de una struct que necesita Tokio.
   Lo único que **no** se reproduce es la normalización: se llama a la de verdad,
   `mesh_quality::voto::normalizar`. Si alguien cambia el desempate en `ingress.rs` sin cambiar
   aquí, este documento miente y ningún test lo detecta. Está dicho para que se sepa dónde mirar.
   (En la `v3.2.0` la función era `crate::ingress::normalizar_voto`; la `v3.3.0` la movió a la
   biblioteca y el ingress la reexporta con el mismo nombre, así que sigue siendo una sola.)

4. **No dice qué agregación elegir en un despliegue.** Dice que `vote` puede ser peor que no
   agregar cuando los especialistas comparten lagunas, y que `quality` necesita un juez con el que
   se pueda medir algo. `docs/targets.md` §2.3 sigue abierto: el juez de referencia no es una
   medida de calidad, es un instrumento para ordenar candidatas.

## Por qué la medición vivía en `src/` — y cómo se arregló en la `v3.3.0`

El ticket pedía `crates/core/hecate-node/tests/quality_swarm.rs`. **Ese fichero no podía funcionar
en la `v3.2.0`, y no era cuestión de esfuerzo**: `hecate-node` declaraba `[[bin]] path =
"src/main.rs"` y **no** declaraba `[lib]`, así que un fichero de `tests/` era un crate aparte que
sólo ve la API pública de una biblioteca que no existía. `benchmark_quality` estaba declarado con
`#[cfg(test)] mod benchmark_quality;` en `main.rs`: era alcanzable desde dentro del binario y desde
ningún sitio más.

La alternativa —incluirlo con `#[path]` desde `tests/`— compilaría los veinte tests de ese módulo
**otra vez** dentro del binario de integración, y `rust_tests` sale de `cargo test --list`, así que
la cifra del proyecto habría subido con pruebas duplicadas. Se midió donde el banco ya vivía.

La corrección de fondo, anunciada aquí como «si alguna vez hace falta reutilizar el banco desde
fuera», es la que hizo el ticket 6 de la `v3.3.0`: **`quality.rs` y `benchmark_quality.rs` son ahora
el crate `mesh-quality`**, y `hecate-node` declara una `[lib]` de tres `pub use` para que ninguna
ruta existente cambie. Ya no hay excusa para medir dentro de `src/`, y la fila 25 de
`docs/audit/divergences.md` está cerrada.
