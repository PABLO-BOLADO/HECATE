# ADR 0045 — El backlog es finito y gestionado

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.1` → `v4.0.0`
- **Sustituye**: la parte de la Regla 13 que exigía «≥10 tickets activos o no hay release»
- **Medición de partida**: [`backlog-p64-p68.md`](../operations/backlog-p64-p68.md) y
  [`backlog-classified.md`](../operations/backlog-classified.md)

## Contexto

Cinco prompts seguidos abrieron más de lo que cerraron. El recuento real, extraído de los títulos de
los prompts 64 a 68 y comprobado fila a fila:

| prompt | tickets | cerrados | falsados | eliminados | bloqueados | abiertos |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 32 | 15 | 3 | 12 | 2 | 0 |
| 65 | 16 | 10 | 2 | 4 | 0 | 0 |
| 66 | 10 | 9 | 1 | 0 | 0 | 0 |
| 67 | 31 | 13 | 0 | 9 | 4 | 5 |
| 68 | 32 | 16 | 2 | 6 | 4 | 4 |
| **total** | **121** | **63** | **8** | **31** | **10** | **9** |

El enunciado del prompt 69 decía **118 abiertos**. Son **121 heredados**, **71 resueltos** (63
cerrados con evidencia y 8 falsados con su número) y **19 filas abiertas** —de las que salen once
trabajos únicos—. La diferencia no es cosmética: la cifra de 118 contaba dos veces los 37 tickets que
el propio prompt 69 proponía, y nadie llevaba la cuenta de los cierres.

Y el problema de fondo no es el número, es la forma: **cada sesión abría treinta tickets y cerraba
cinco**, y una lista que solo crece deja de ser un plan. La Regla 13 («≥10 tickets activos o no hay
release») empujaba justo en la dirección contraria: premiaba abrir.

## Decisión

Cuatro reglas nuevas, vinculantes, con comprobación en la puerta.

### Regla 25 · El backlog tiene un límite duro de quince

En cualquier momento hay **como máximo quince tickets abiertos**. Si se abre uno, se cierra otro. El
límite no es un objetivo que se pueda cumplir al final del prompt: es una restricción que se aplica al
abrir.

### Regla 26 · Un ticket sin dueño y sin fecha no existe

Cada fila de [`backlog.md`](../operations/backlog.md) declara `id | título | abierto_en | dueño |
deadline | estado | criterio_cierre | criterio_eliminacion`. El dueño es **el archivo donde vive el
trabajo**, no una persona: un archivo se puede comprobar, una asignación verbal no.

### Regla 27 · Lo que se abandona se documenta, no desaparece

Un ticket que no se va a cerrar se **elimina formalmente** con un ADR que diga qué se intentó, por qué
no se hace y cuándo se reabriría. Cada fila con `estado=eliminado` referencia su ADR.

### Regla 28 · El release se emite con backlog gestionado, no con backlog cero

La `v4.0.0` se emite si (a) el backlog está en ≤15 abiertos con dueño y fecha, (b) están priorizados y
(c) el resto está cerrado, falsado o eliminado con ADR. **No exige que las vías A, B o C se cumplan.**
Exige no acumular sin gestionar, que es lo que se puede exigir de verdad.

Esto **sustituye a la Regla 24** («el release `v4.0.0` requiere ≥1 vía con inferencia real»). Esa regla
tenía un defecto de diseño: ataba la publicación del **estado del proyecto** a un logro de
**investigación** que depende de hardware. Un proyecto que no puede publicar su estado hasta que le
salga un experimento deja de publicar su estado.

## Consecuencias

- **Lo que se gana**: un backlog que se puede leer entero y un release que no depende de la suerte de
  un experimento. El proyecto puede decir «estamos aquí» sin mentir y sin esperar.
- **Lo que se pierde**: la presión que la Regla 13 metía para no dormirse. Se compensa con la fecha
  límite por ticket, que es más concreta que un contador.
- **Riesgo asumido**: quince tickets pueden quedarse quietos quince semanas. La revisión trimestral
  del backlog está en la tabla §4 de `backlog.md`, y el gate falla si se supera el límite, no si no se
  avanza. No hay automatismo que obligue a avanzar; se declara en vez de fingirlo.

## Verificación

El paso 24 de `scripts/verify.sh` ejecuta `scripts/check-rules.py --backlog`, que falla si:

1. `docs/operations/backlog.md` no existe;
2. hay más de quince filas con `estado=abierto`;
3. alguna fila abierta no declara dueño, deadline, criterio de cierre o criterio de eliminación;
4. alguna fila con `estado=eliminado` no referencia un ADR existente.

## Nota sobre la numeración

Este ADR toma el **0045** porque el `0041` nunca se creó: el prompt 64 lo reservó para la «decisión
final» y la decisión se publicó en el `0042`. El índice de ADR declara los huecos `0030`, `0038` y
`0039`; el `0041` se añade a esa lista en el mismo commit que este documento.
