# Una sola fuente de latencia — el factor 11,93× que invertía el 43 % del reparto

> Ronda 75, ticket **T12**. Defecto 2 del [ADR 0072](../adr/0072-profile-correction.md).
> Artefacto: [`examples/router-latency-source.json`](../../examples/router-latency-source.json).
> Instrumento: `cargo test -p hecate_node --test four_metrics metrica_29`.

## 1 · Lo que se sabía y lo que no

El [ADR 0072](../adr/0072-profile-correction.md) dejó escrito que había un factor **5,8×** entre la
latencia que el perfil guardaba dentro (5 691–13 225 ms) y la que mide la nota que se evalúa
(902–2 278 ms). Lo que **no** estaba medido es cuántas decisiones de reparto cambia eso.

Este ticket responde a esa pregunta con el mismo tejido, las mismas notas del juez y los mismos
requisitos: **lo único** que cambia es de dónde sale la latencia del término de coste. La fórmula de
utilidad y sus pesos no se tocan (R3): cambiar a la vez la fuente y la combinación haría imposible
saber cuál movió el resultado.

## 2 · El resultado

| | valor |
| --- | ---: |
| factor peor medido | **11,93×** |
| el peor caso, en cifras | **5 691 ms** en el perfil frente a **477 ms** medidos |
| **decisiones que cambian** | **60 de 140** |
| categorías afectadas | **código, depuración y uso de herramientas**, las tres completas (20 + 20 + 20) |

El factor de 11,93× es **el doble del 5,8× que el ADR estimaba**, porque se calcula célula a célula:
la discrepancia peor es la de `qwen2.5-0.5b` (5 691 ms declarados contra 477 medidos), no la de un
promedio.

## 3 · Dónde caen las 60 decisiones, y por qué eso importa

Las 60 tareas están **todas** en las tres categorías donde el perfil v4 dice que **no hay nicho**:

| categoría | delta del nicho (T01) | ¿IC excluye el cero? | decisiones que cambian |
| --- | ---: | --- | ---: |
| código | +0,0019 | no | **20 de 20** |
| depuración | +0,0067 | no | **20 de 20** |
| uso de herramientas | +0,0698 | sí, al límite | **20 de 20** |
| el resto (4 categorías) | — | — | **0** |

En las cuatro categorías con `qwen2.5-3b` como ganadora no cambia nada: la celda buena es la misma y
es la más lenta en las dos fuentes, así que el coste relativo no se mueve. **La latencia equivocada
importa exactamente donde el reparto estaba dudando.**

Con la latencia del perfil, la célula pequeña parecía **más cara** de lo que es (5 691 ms declarados
frente a 477 reales) y el reparto se iba a la grande. Con la latencia medida, la pequeña es barata de
verdad y el reparto la elige en las categorías donde da igual cuál responda.

## 4 · Qué se ha cambiado en el código

`examples/expert-profiles-v4.json` **no guarda ninguna latencia** dentro de las células, y su campo
`latencia_fuente` apunta a `examples/model-quality.json`. Un perfil con su propia latencia es el
defecto, no el dato: si el perfil lleva la latencia, dos consumidores pueden leer latencias distintas
del mismo tejido y ninguno de los dos sabrá que discrepan.

El test tiene la fuente como **parámetro** (`FuenteDeLatencia::Calidad` frente a `::PerfilV3`), de
forma que la comparación es reproducible y no una afirmación del documento.

## 5 · Qué **no** hace este ticket

- **No adopta la fuente nueva en producción**: `crates/core/mesh-router/src/expert_profile.rs` sigue
  leyendo `ExpertProfile::latencia_p50_ms`, que **es** el campo que cada consumidor rellena. Lo que
  este ticket fija es que **el consumidor que evalúa rellena ese campo desde `model-quality.json`**, y
  la medición demuestra que hacerlo cambia 60 decisiones. Cablear la fuente en el binario es trabajo
  del ticket siguiente, no de una medición.
- **No mejora la nota.** El T02 ya usa la fuente correcta y sigue perdiendo 0,1605. Este ticket
  explica por qué las mediciones anteriores eran erráticas, no rescata la tesis.
- **No toca los pesos.** Ver la sección 1.
