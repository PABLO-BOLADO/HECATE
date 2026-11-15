# ADR 0135 · R103 · La capacidad se mide al abrir y al cerrar la ronda, y las dos cifras viajan

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R11, R38, R90, R103
- **Reformula**: [`0120-r38-reformulated.md`](0120-r38-reformulated.md) en el alcance, no en el umbral
- **Ticket**: T6 de la ronda 84

## 1 · El hueco que R103 tapa

R38 se mide **contra el release anterior con cambio real de instrumento** (R90), y eso da la cifra
honesta del proyecto: `70,38 %` frente a `v4.3.0`, con un delta de **−4,03**.

**Pero esa cifra no informa de si la ronda que acaba de terminar ha servido de algo.** Una ronda que no
mueve la capacidad y una ronda que la mueve +3 pueden publicar el mismo `−4,03` contra `v4.3.0`,
porque las dos se comparan con la misma vara.

## 2 · La regla, con sus dos cifras

**R103 · Toda ronda publica dos cifras de capacidad, y ninguna de las dos se sustituye por la otra.**

| cifra | contra qué | para qué |
| --- | --- | --- |
| **capacidad absoluta** | la vara vigente, que hoy es `v4.3.0` | cumplir R38 |
| **Δ de la ronda** | el estado al **abrir** la ronda | saber si la ronda sirvió |

1. **La cifra de apertura se mide antes de tocar nada** y se escribe en el baseline de la ronda.
2. **La cifra de cierre se mide sobre el árbol final** y se publica con la de apertura al lado.
3. **El Δ determina el tipo de release**, según el criterio conjunto de R38 y R90: si no hay `+2,00`
   acumulado **y** no hay Δ positivo en la ronda, la versión es un `.1`.

**En esta ronda, las dos cifras son iguales: `70,38 %` y `Δ = 0,00`.** No se ha medido capacidad nueva
porque ninguna de las palancas que la moverían está implementada — la síntesis de fragmentos queda como
`propuesta_con_ADR` (ADR 0131).

## 3 · Por qué la apertura se mide y no se copia

**Una cifra copiada del prompt no es una medición.** El baseline de esta ronda se midió con
`compute-capacity.py` sobre el árbol de `v4.3.2`, y coincide con la publicada: `70,38 %`. Se comprobó
porque **una cifra que se copia deja de vigilarse**.

## 4 · Lo que este ADR no permite

- **No permite bajar el umbral de R38.** Sigue en `+2,00`.
- **No permite publicar el Δ de la ronda como si fuera la capacidad absoluta.** Son dos preguntas:
  «¿dónde está el sistema?» y «¿ha mejorado en estos días?».
- **No permite declarar Δ positivo sin la cifra de apertura medida en esa misma ronda.**
- **No permite omitir el Δ cuando sale cero.** Un cero publicado es información: dice que la ronda
  corrigió instrumentos y no añadió capacidad.
