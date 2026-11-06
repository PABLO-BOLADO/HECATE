# Ninguna formulación gana: P1 sobrevive por no perder

- **Fecha:** 2026-11-06
- **Ticket:** T50
- **Regla:** R69 · [ADR 0106](../adr/0106-formulacion-cierre.md)

## 1 · La pregunta

¿Alguna de las cuatro formulaciones supera `score(P1) + 0,03` con `p < 0,05` **en los dos bancos
ciegos**? Si sí, es la formulación adoptada. Si no, ADR de cierre (T51).

## 2 · La respuesta

| formulación | Δ sobre P1 (ciego 1) | Δ sobre P1 (ciego 2) | `p < 0,05` en los dos | ¿adoptada? |
| --- | ---: | ---: | --- | --- |
| P1 | — (referencia) | — (referencia) | **no** (0,125 y 0,500) | — |
| P2 | **−0,0673** | **−0,0406** | no | **no** |
| P3 | +0,0012 | +0,0052 | no | **no** |
| P4 | −0,0673 | −0,0406 | no | **no** |

**Ninguna. Ni una sola.**

## 3 · Qué se adopta entonces

**Se adopta P1**, y se dice con precisión por qué: **no porque gane, sino porque es la única que no
pierde** y porque ya era la referencia. Adoptar P3 por +0,0012 sería elegir una formulación por una
diferencia que el propio juez no puede resolver (su Δ mínima es de centésimas, y la del score es de
milésimas).

**Se descarta P2 y P4 con cifra**, no por criterio: pierden entre 0,041 y 0,067 en los dos bancos, en
la misma dirección las dos veces. Es el resultado más sólido de todo el A/B.

## 4 · Lo que esto significa para la tesis

La formulación **no era el problema**. La ronda 78 concluyó que «componer por paso no arregla la
resta»; esta ronda lo confirma en bancos ciegos y añade que **ninguna de las cuatro variantes cambia
la significación**:

| formulación | `p` en ciego 1 | `p` en ciego 2 |
| --- | ---: | ---: |
| P1 | 0,125 | 0,500 |
| P2 | 1,000 | 0,500 |
| P3 | 0,125 | 0,500 |
| P4 | 1,000 | 1,000 |

**Ocho valores de `p`, ninguno por debajo de 0,05, y el mejor (0,125) empatado con el control negativo
a 3.** Cambiar cómo se unen los textos no mueve el resultado porque el problema no está en cómo se
unen.

## 5 · La consecuencia para el ADR 0106

El ADR tiene que cerrar la línea **de formulaciones**, no la de composición entera. Lo que se cierra
es: «variar la forma de concatenar o de componer por paso no produce capacidad emergente medible con
`EmbeddingJudge` a 0,60». Lo que queda abierto es si **verificar** cada paso en vez de puntuar texto
produciría algo — y eso exige un juez distinto, no una formulación distinta.
