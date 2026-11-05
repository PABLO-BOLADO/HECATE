# ADR 0071 · R52: la tesis es «intersticio + suma», y se mide con la frontera de Pareto

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Sustituye a:** la formulación de la Regla 40 (ADR 0063) y la de [ADR 0067](0067-thesis-reframed.md).
- **Evidencia:** `examples/emergence-rescored.json`, `examples/model-quality.json`,
  `docs/benchmarks/pareto-frontier-v75.md`.

## 1 · Las dos formulaciones anteriores, y por qué ninguna vale

| formulación | dónde | qué le pasó |
| --- | --- | --- |
| «el organismo supera a su mejor célula» | ADR 0042 | **falsada** en `metrica_27`: el organismo pierde 6,4 % pagando 32 % más tokens |
| «mantiene la fiabilidad con más nodos» | ADR 0067 | correcta pero **débil**: mide una no-pérdida, no un valor propio |

Las dos miden **dominancia**: «¿es mejor que?». Y la dominancia es la pregunta equivocada para un
organismo pluricelular, porque un tejido no compite con su célula: **la contiene y la excede de otra
manera**.

## 2 · La formulación correcta

> **El tejido vive a la vez en el intersticio —lo que existe entre las células— y en la suma —lo que
> existe como unión. No es mejor que la célula: es distinto y complementario.**

Dos partes, las dos medibles por separado:

- **Intersticio**: el routing, el consenso, la coordinación, la disponibilidad. Es lo que **no está
  en ninguna célula** y aparece cuando hay más de una.
- **Suma**: la cobertura, la redundancia, el transporte múltiple. Es lo que la unión **tiene y la
  célula no**, sin que ninguna célula haya mejorado.

## 3 · La métrica correcta es la frontera de Pareto, no la dominancia

Un punto está **en la frontera** si no hay otra configuración que lo mejore en **todas** las
dimensiones a la vez. Cinco dimensiones, cada una con su fuente:

| dimensión | qué mide | fuente |
| --- | --- | --- |
| `score` | nota media del juez | `emergence-rescored.json` |
| `latencia_p50` | ms de la tarea media | `model-quality.json` |
| `tokens` | tokens por tarea | `cascada-frontera.json` |
| `disponibilidad` | n.º de transportes de primera | `compute-capacity.py` |
| `redundancia` | n.º de células que resuelven cada tarea | `examples/` del banco |

### El ejemplo que demuestra por qué Pareto y no dominancia

```
constante : 0,5645 score · 2859 ms · 11,8 tok
oráculo   : 0,6154 score · 2140 ms · 16,5 tok
```

El oráculo **gana en score y en latencia** y **pierde en tokens**. Con la lógica de dominancia,
«el oráculo domina a la constante» sería falso (pierde tokens) y «la constante domina» también.
**Los dos están en la frontera**: no se puede mejorar uno sin empeorar otro. Eso no es un empate: es
que **son dos soluciones distintas a dos problemas distintos**, que es exactamente lo que un tejido
aporta.

## 4 · Qué se mide y qué se declara

`docs/benchmarks/pareto-frontier-v75.md` publica:

```
configuración | score | latencia | tokens | disponibilidad | redundancia | en_frontera
```

Y el veredicto, con una regla de redacción que el check hace cumplir: **el informe no puede decir
«domina» ni «supera»**. Tiene que decir **«está en la frontera»** o «no está», y con qué cifra. Un
informe que vuelve al vocabulario de dominancia está midiendo la tesis falsada otra vez.

## 5 · Lo que este ADR **no** hace

- **No** borra `I(N)` ni las dos formulaciones anteriores: quedan como resultado negativo, que hay
  que poder releer.
- **No** sube la capacidad por sí solo: un cambio de formulación no mueve el número hasta que el
  ítem que lo mide cambie de definición, y eso exige medición nueva.
- **No** declara que el tejido esté en la frontera. Eso lo dice la medición de
  `pareto-frontier-v75.md`, y si sale que no, se publica que no.
