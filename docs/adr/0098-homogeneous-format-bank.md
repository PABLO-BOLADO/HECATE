# ADR 0098 · El banco de formato homogéneo: una hipótesis sobre la causa, no una excusa

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R69 (la composición se mide; su causa se ataca con una hipótesis declarada)

## 1 · La hipótesis

La ronda 77 midió que **concatenar resta** en 51 de 61 tareas. La causa candidata que quedó viva
—después de falsar la del relleno— es **el registro**:

> Si los dos pasos están en registros distintos —una línea de código junto a una fecha, un párrafo
> junto a un número—, el texto unido no se parece a ninguna referencia, y el juez lo penaliza por
> una razón que no tiene que ver con la composición.

**Si eso fuera cierto, un banco donde los dos pasos tienen el mismo registro debería componer
mejor.** Eso es lo que se mide aquí.

## 2 · El criterio, declarado antes de medir

Dos referencias son del mismo registro si:

1. **ninguna pasa de 60 caracteres**, y
2. **la mayor no llega al doble de la menor**.

Son dos condiciones **falsables y baratas**. No pretenden capturar «registro» en abstracto: capturan
«referencias cortas y de longitud parecida», que es la parte del registro que se puede medir sin un
clasificador. **La diferencia entre la hipótesis y su operacionalización se dice aquí y no se
disimula.**

Se declaran antes de medir por la razón de siempre: un criterio elegido después del resultado se
elige para que el resultado salga.

## 3 · Qué se mide

**P2 sobre el banco homogéneo**, contra **P2 sobre el banco mixto**. Las dos cifras juntas:

| | banco mixto | banco homogéneo |
| --- | --- | --- |
| tareas | el del banco de la ronda | las que pasan el criterio |
| `score` del tejido | — | — |
| `p` | — | — |

**Ninguna de las dos se publica sola.** Una sola cifra no dice si el formato importa; las dos,
enfrentadas, sí.

## 4 · Los tres desenlaces posibles, y qué significa cada uno

| desenlace | lectura |
| --- | --- |
| el homogéneo **compone mejor** | el formato era parte de la causa; la ronda 77 identificó el mecanismo, no solo el síntoma |
| el homogéneo **compone igual** | el formato **no** es la causa; la concatenación resta por otra razón, y esa razón sigue sin identificarse |
| el homogéneo **compone peor** | el criterio selecciona tareas más fáciles de confundir; la hipótesis se falsa y se dice |

**Los tres se publican con la palabra que les toca.** El segundo desenlace es el más probable dado
que la ronda 77 ya falsó la explicación del relleno, y sería un resultado: saber que el formato no
explica la resta acota dónde buscarla.

## 5 · Lo que este ADR prohíbe

- **Prohibido cambiar el criterio de 60/2,0 después de ver la cifra.** Está escrito arriba.
- **Prohibido publicar solo la cifra del banco homogéneo.** Se publican las dos o ninguna.
- **Prohibido usar el banco homogéneo como banco principal.** Es un banco de **causa**, no de
  capacidad: nace de un filtro que se eligió mirando las referencias, y eso lo hace más fácil de
  componer por construcción.
- **Prohibido llamarlo «banco de validación».** La validación es la del ADR 0093 y es otra.

## Verificación

El banco se genera con `python scripts/measure-collective-intelligence.py --formulacion p2
--formato-homogeneo --sufijo v78-hom`, el criterio vive en `HOMOGENEO_MAXIMO` y `HOMOGENEO_RAZON` de
ese script, y las dos cifras se publican juntas en
[`composicion-por-paso-v78.md`](../benchmarks/composicion-por-paso-v78.md), que es lo que comprueba
`python scripts/check-rules.py --solo-composicion` (paso 56 de `verify.sh`).
