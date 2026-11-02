# Prompt 67 · T5 — La métrica del release, y por qué no es `metrica_27`

> El prompt 67 pedía «extender `metrica_27`» para que midiera la vía A. Se hace **sobre
> `metrica_28_hibridos`**, que es la que mide la cascada, y **`metrica_27_tesis` no se toca**. La
> desviación está medida, no es una preferencia.

## 1 · El error del enunciado, con la evidencia

> «`metrica_27_tesis` mide la cascada con verificación y da 0,6009. `metrica_27` es ahora la métrica
> **del release**.»

```console
$ git grep -n "fn metrica_2[78]" -- crates/core/hecate-node/tests/four_metrics.rs
crates/core/hecate-node/tests/four_metrics.rs:5974:fn metrica_27_tesis() {
crates/core/hecate-node/tests/four_metrics.rs:6221:fn metrica_28_hibridos() {
```

| métrica | qué mide | qué publica |
| --- | --- | --- |
| `metrica_27_tesis` | la tesis: constante, `ODAR`, `utility_matching`, oráculo | 0,5645 · 0,5645 · 0,5282 · 0,6154 — **sin cascada** |
| `metrica_28_hibridos` | los dos híbridos, incluida la **cascada con verificación** | **0,6009** con fracción 0,50 |
| `metrica_29_frontera_de_la_cascada` | **nueva**: barre la fracción y publica la frontera | ver [`route-a-v40.md`](../benchmarks/route-a-v40.md) |

El 0,6009 es de `metrica_28`. `metrica_27` **no puede** contener la cascada: compara políticas que
eligen **una** célula por tarea, y una cascada elige **dos respuestas**.

## 2 · Por qué meter la cascada en `metrica_27` habría sido un error, no una ampliación

`metrica_27` es honesta por una propiedad concreta: **compara una política contra una constante con la
misma vara de coste**, y su aserción `assert_eq!(odar.desvios, 0)` documenta la falsación. Si se le
añade una fila que paga dos respuestas:

- la columna `tokens` dejaría de ser comparable entre filas —unas cuentan una respuesta y otras dos—;
- la media de `score` mezclaría políticas de una respuesta con una de dos;
- y el lector no tendría forma de saber cuál es cuál sin leer el código.

Es el mismo defecto que el prompt 63 encontró al restar dos jueces distintos: **una tabla cuyas filas
no comparten unidad no es una tabla, es una lista.**

## 3 · Lo que se hizo en su lugar

1. **`metrica_27_tesis` intacta.** Su cifra sigue siendo la de la falsación, y el ADR 0043 la cita.
2. **`metrica_28_hibridos` intacta.** Su fila de 0,50 sigue siendo el punto publicado.
3. **`metrica_29_frontera_de_la_cascada`**, nueva, con tres partes:
   - barrido de 50 puntos de la fracción verificada, con `score`, `tokens` y `p50`;
   - la **frontera**: el mínimo de tokens que alcanza el score objetivo, y el veredicto de la vía A;
   - la **vía (b) de la Regla 17**: la tesis por la puerta de atrás, con las tres condiciones.
4. **`metrica_29` es la métrica del release.** Publica el veredicto de las dos condiciones que la
   Regla 17 admite para la `v4.0.0` que dependen de software.

## 4 · Lo que la métrica nueva exige, y puede fallar

```rust
assert!(pareja[1].1 >= pareja[0].1);            // escalar más nunca escala menos
assert!(*score_total >= base_score);            // verificar el 100 % no pierde contra la constante
assert!(!filas.is_empty());                     // el barrido produce algo
```

Y una cuarta que sólo se aplica si el veredicto es «cumplida»:

```rust
assert!(s > base_score && tk <= base_tokens && p50 <= base_p50);
```

Es la que impide el verde vacío: un veredicto de tesis confirmada sin un punto que lo sostenga sería
una impresión con formato de resultado.

**No hay aserción sobre el veredicto.** Un fracaso de la vía A no es un fallo del código, y un test
que se pone rojo cuando la ciencia avanza hacia atrás es un test que alguien borrará.

## 5 · La tabla de la vía A, completa

| configuración | score | tokens | p50 (ms) | Δ constante |
| --- | ---: | ---: | ---: | ---: |
| constante | 0,5645 | **11,757** | **2859,1** | 0 |
| cascada, fracción 0,02 | 0,5652 | 11,771 | 2859,1 | +0,0007 |
| cascada, fracción 0,12 | 0,5711 | **14,779** | 2877,3 | +0,0066 |
| cascada, fracción 0,42 | 0,5952 | 20,200 | 3129,5 | +0,0307 |
| cascada, fracción 0,50 (publicada) | 0,6009 | 21,200 | 3129,5 | +0,0364 |
| **cascada, fracción 0,52 (mínimo con 0,6009)** | 0,6012 | **21,500** | 3129,5 | +0,0367 |
| oráculo (fracción 0,92) | 0,6154 | 25,100 | 4498,9 | +0,0509 |

**La fila 0,12 llega a 14,779 tokens** — el objetivo de coste — **con 0,5711 de score**, que es medio
punto por debajo. **La fila 0,52 llega a 0,6012 de score — el objetivo de calidad — con 21,5 tokens.**
Ninguna fila cumple las dos, y la tabla entera es monótona: no hay un punto escondido entre medias.

## 6 · Lo que queda pendiente en T5

El ticket pedía además «añadir el modo vía B si hay nodos». No hay nodos: la vía B no se ha podido
medir, y su ticket (T15–T18) queda bloqueado con el motivo escrito en
[`route-b-v40.md`](../benchmarks/route-b-v40.md). No se simula.
