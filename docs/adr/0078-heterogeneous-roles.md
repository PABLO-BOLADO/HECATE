# ADR 0078 · Roles heterogéneos, como en la naturaleza (R61)

- **Estado:** aceptado, **vinculante**.
- **Fecha:** 2026-11-06
- **Cumple:** R61 del prompt 76, y desarrolla la pieza 2 del [ADR 0077](0077-objective-at-fire.md).
- **Porqué existe:** sin heterogeneidad de roles, «inteligencia colectiva» es agregación. Esta es la
  pieza que convierte el eslogan en algo medible.

## 1 · La metáfora biológica, completa

Un tejido no es un montón de células iguales. Funciona porque las células **se diferencian**:

| tipo | en biología | qué hace | coste |
| --- | --- | --- | --- |
| **Diferenciada** | neurona, célula muscular, glóbulo rojo | **una** cosa, excelente; el resto, pobres o imposible | pierde plasticidad |
| **Madre / multipotencial** | hematopoyética, mesenquimal | muchas cosas aceptables, ninguna excelente | no destaca en nada |
| **De reserva** | linfocito de memoria, adipocito | no se activa hasta que las demás fallan | cara de mantener |

**Un tejido con solo células diferenciadas es frágil** (si cae la neurona, no hay quien piense). **Con
solo multipotenciales es mediocre** (todo aceptable, nada excelente). **Con solo de reserva no
funciona** (nadie hace el trabajo). El tejido necesita **las tres y una decisión de cuál activar**.

## 2 · El enum, en código

```rust
pub enum RolDeCelula {
    /// Excelente en ≥1 dimensión, pobre en las demás.
    Specialist { niche: Vec<Dimension> },
    /// Aceptable en todas, excelente en ninguna.
    Multipotential,
    /// Solo se activa cuando los demás fallan.
    Reserve,
}
```

**El rol no es una etiqueta que se escribe a mano: se deriva del perfil medido.** La regla de
derivación va en el instrumento (`scripts/measure-roles-v76.py`) y es esta:

| condición medida | rol asignado |
| --- | --- |
| alguna categoría con `delta ≥ 0,10` sobre la mediana de las células **y** Holm la acepta | `Specialist { niche }` |
| todas las categorías dentro de ±0,10 de la mediana, ninguna destacada | `Multipotential` |
| ninguna categoría por encima del umbral de resolución, pero contribuye a la red | `Reserve` |

Los umbrales (0,10 y el de resolución 0,70) se declaran aquí **antes de clasificar** y no se mueven.

## 3 · Lo que hace que esto sea emergencia y no un ensemble

**El tejido DECIDE dinámicamente qué rol activar por tarea.** Si los roles fueran fijos, sería un
ensemble estático. Si el tejido no decidiera, sería un router.

> **roles declarados + decisión dinámica = inteligencia colectiva emergente**

La decisión tiene que ser **observable**: cada tarea del banco compuesto declara `requires_roles`, y
la medición publica `roles_activados | score | éxito` por tarea. Un veredicto sin esa traza no cuenta.

## 4 · Las tres configuraciones contra las que se compara

| configuración | qué hace | qué representa |
| --- | --- | --- |
| **Specialist fijo** | cada tarea va **solo** a la especialista de su dimensión | el tejido sin plasticidad |
| **Multipotencial** | cada tarea va a la célula multipotencial | el tejido sin especialización |
| **Híbrido dinámico** | el tejido elige rol por tarea | **el producto** |

**Criterio de esta regla:** el híbrido dinámico **debe ganar al menos 2 de las 3 configuraciones en al
menos 2 dimensiones** (score, cobertura, fiabilidad a fallo) con **p < 0,05**.

> **Si el híbrido dinámico no gana a Specialist fijo y a Multipotencial, la emergencia no existe y el
> tejido es solo un router con etiqueta.**

Esa frase es el criterio de falsación de este ADR y está escrita antes de medir.

## 5 · La justificación con lo que el prompt 75 midió

El [ADR 0073](0073-specialized-vs-multipotential.md) ya midió A/B/C sobre el banco de 140:

| dimensión | A (especializado) | B (multipotencial) | gana |
| --- | ---: | ---: | --- |
| score | **0,5700** | 0,4968 | A |
| cobertura | **37** | 25 | A |
| redundancia | 0,2643 | **0,3857** | B |
| latencia | **1 238,9 ms** | 1 268,2 ms | A |
| tokens | **29,3** | 37,3 | A |
| fiabilidad al caer una célula | 0,2643 (**0,0143** si cae `qwen2.5-3b`) | **0,2929** (0,0857) | B |

**A gana 3, B gana 2, C empata 1. Ninguna gana en todas.** Eso es lo que justifica que el tejido
necesite **roles**, no una configuración: la especialización compra calidad y vende fiabilidad; el
multipotencial compra fiabilidad y vende calidad. **El híbrido es la única respuesta que no pierde
ninguna de las dos, y por eso hay que medirlo en vez de suponerlo.**

## 6 · Lo que este ADR **no** dice

- **No dice que el híbrido gane.** Dice cómo se comprueba que gane y qué pasa si no.
- **No cambia los roles de las células existentes.** Los declara a partir de lo ya medido.
- **No sustituye al ADR 0073.** Lo usa como dato de partida; el 0073 midió configuraciones estáticas,
  este mide roles dinámicos.
