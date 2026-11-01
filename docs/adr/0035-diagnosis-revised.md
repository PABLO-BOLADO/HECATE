# ADR 0035 · El diagnóstico de los últimos cuatro releases, revisado

- **Fecha:** 2026-11 (prompt 57)
- **Estado:** Aceptado
- **Es el gate del release:** si el diagnóstico hubiera cambiado de raíz, el roadmap se reescribía.
  **No cambia de raíz.** Se emite release.

## Contexto

Los ADR 0027, 0028, 0029, 0031 y 0032 se escribieron midiendo con `MockEvaluator`, del que el ADR 0033
demostró después que es 90,76 % longitud y que tiene κ negativo contra todos los demás jueces. La
fase 2 del prompt 57 re-midió lo que se podía re-medir con el juez nuevo (tickets 10, 11 y 12).

## La tabla de validez

| ADR | Afirmación | Estado | Motivo |
| --- | --- | --- | --- |
| 0027 | La cobertura emergente es +17 tareas (12,1 %) | **INVALIDADA** | Con el juez nuevo son **+3 tareas (2,1 %)**. La proporción de tareas exclusivas de la unión cae de 21,8 % a 7,1 % |
| 0027 | 4 de 6 células son redundantes | **MATIZADA** | Con el juez nuevo son **5 de 6**. La redundancia es mayor, no menor |
| 0027 | `smollm2-135m` nunca es elegida | **INVALIDADA** | Con el juez nuevo **ninguna célula es débil**. Pero su nota media (0,2860) sigue siendo la peor: el recuento de victorias no distingue «no sirve» de «el resto está peor» |
| 0028 | La especialización tiene un techo del 37,5 % | **MATIZADA** | El 37,5 % era la línea base de una constante medida con el juez viejo. Con el juez nuevo la mejor constante es `qwen2.5-3b` (**0,5645**) y el margen del oráculo sobre ella es **0,0509**, no 0,1240 |
| 0029 | El margen del router sobre la constante es +0,1240 | **INVALIDADA como cifra de calidad** | Se midió contra `llama-3.2-3b`, que era la mejor **con el juez viejo**. La mejor con el juez nuevo es `qwen2.5-3b`. El margen real disponible es **0,0509** |
| 0029 | El techo es de la política, no del banco | **VÁLIDA** | El razonamiento es independiente del juez: se midió oráculo, constante y router sobre las mismas tareas. La cifra cambia; la estructura del argumento no |
| 0031 | La paridad exacta con la constante se cumple (`assert_eq!`) | **VÁLIDA** | Es una igualdad de sumas que no consulta al juez |
| 0031 | `%_margen_capturado = 0,0 %` | **RE-MEDIDA (prompt 58, ticket 5)** | ⚠ La razón que dio este ADR era **falsa**: el fallback no decide «con» el juez. `elige()` sólo consulta requisitos y tabla de evidencia; el juez entra al construir la tabla. Re-medido: **−6,0 %** con el juez viejo, **−1,6 %** con `EmbeddingJudge`. Sigue sin capturar margen, pero ahora se sabe que no es culpa del juez (`fallback-final-v3.md`) |
| 0032 | El juez es el cuello de botella raíz | **VÁLIDA, y queda corta** | El bloqueo es anterior: **ninguno de los cuatro jueces puede puntuar sin referencia**, salvo el viejo. No era «elegir mejor juez», era «no hay con qué juzgar» (ADR 0034) |
| 0033 | El juez premia longitud: loro 140/140, `R² = 0,9076` | **VÁLIDA** | Re-verificada en la fase 0 del prompt 57, dígito a dígito |

## Lo que cambia de raíz y lo que no

**No cambia de raíz.** El roadmap no se reescribe: el organismo sigue siendo el producto, las cuatro
métricas siguen siendo las cuatro, y la pieza que falta sigue siendo la misma —conectar lo que ya
existe con una medida honesta.

**Pero tres cifras publicadas dejan de poder citarse como prueba de calidad:**

1. La cobertura emergente de 17 tareas.
2. El margen del router de +0,1240.
3. La «célula débil» como propiedad del banco.

Ninguna se retira del repositorio. Todas se conservan con su procedencia y su fecha. Lo que cambia
es lo que se puede afirmar con ellas, y esta tabla es lo que lo dice.

## El patrón que este ADR deja escrito

Los tres números invalidados comparten la misma forma: **se comparó contra una alternativa que el
propio juez sesgado había elegido**. La constante `llama-3.2-3b` era la mejor *según el juez que
premia longitud*; la cobertura contaba tareas «resueltas» *según ese mismo juez*; y la célula débil
se definía por no ganar nunca *bajo ese juez*.

El error no fue medir mal. Fue **elegir el punto de comparación con el instrumento que se estaba
midiendo**, que es la forma más limpia de confirmarse a uno mismo.

## Consecuencia operativa

1. Toda cifra de calidad del repositorio publicada antes del prompt 57 lleva el asterisco del ADR 0033.
2. La línea base de cualquier comparación de enrutado pasa a ser **la mejor célula medida**, no la que
   se venía usando.
3. La siguiente pieza no es añadir una política: es **exportar el vector de selección del router** para
   poder medirlo con el juez nuevo (condición del ticket 12 y del próximo prompt).

## Condición de reapertura

Se reabre si:

- Se mide el router con el juez nuevo mediante sidecar y el margen resulta mayor de 0,0509.
- Aparece una referencia por petición, que es lo que permitiría juzgar en producción (ADR 0034).
- Se regeneran las respuestas con las células y la matriz de notas cambia de orden.

## Enmienda del prompt 58: el ADR tenía su propio error de instrumento

Este ADR acusó a otros tres ADRs de comparar contra un punto elegido por el instrumento medido. La
corrección del ticket 5 muestra que **este ADR cometió el mismo error por otra vía**: no leyó
`PoliticaDeRepartoConFallback::elige()` antes de afirmar que el fallback decidía «con» el juez.

```rust
// mesh-router/src/fallback_policy.rs — el juez NO entra aquí
#[must_use]
pub fn elige(&self, requisitos: &Requisitos) -> &str {
    self.desvio_para(requisitos)
        .map_or(self.defecto.as_str(), |desvio| desvio.alternativa.as_str())
}
```

`Evidencia` se construye **antes**, con `registrar_puntuaciones`. La decisión es una consulta a una
tabla. Por eso la matriz de notas es un **parámetro** y la re-medición costó cero infraestructura.

**Lo que esto enseña, y es más incómodo que el hallazgo original:** una afirmación sobre el
comportamiento del código se puede escribir sin ejecutarlo y sobrevive un release entero. El ticket
12 del prompt 57 se cerró como «no medible» cuando era medible en una tarde.

**La cifra re-medida no absuelve al fallback** (−1,6 % sigue siendo negativo), pero cambia el
diagnóstico: no falla por el juez, falla por sí mismo. Y convierte la condición de reapertura
número 1 —«medir con el juez nuevo mediante sidecar»— en innecesaria: ya está medida sin sidecar.
