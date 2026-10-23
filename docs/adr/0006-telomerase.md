# ADR 0006 · La fusión de adaptadores se acepta o se rechaza con un informe, no con un promedio

- **Estado:** aceptado
- **Fecha:** 2026-10-23
- **Fase:** 4 del roadmap (`v0.12.0`)

## Contexto

La telomerasa existe para que cada nodo aporte lo que ha aprendido **sin ceder sus datos**: entrena
un LoRA sobre su distribución local y cede `A` y `B`, que son unos miles de parámetros.

Lo que faltaba no era el entrenamiento —`TelomeraseAdapter.fit_local` ya lo hacía— ni el
transporte —hay payload Protobuf desde la fase anterior—. Lo que faltaba era responder la
pregunta que decide si una fusión se aplica o se descarta: **¿cuánto se ha degradado cada tarea?**

## Decisión

### 1. Se promedia la actualización efectiva, no los factores

`merge_deltas` promedia `Δ = (alpha/rank)·B·A` y vuelve a factorizar con una SVD truncada al rango
original. Promediar `A` y `B` por separado —que es lo primero que hace uno— **no** es equivalente:
el producto de promedios no es el promedio de productos, y el resultado puede apuntar a una
dirección que ninguno de los dos adaptadores tenía.

### 2. Toda fusión se mide contra el modelo base, tarea por tarea

`merge_with_report` evalúa cada tarea dos veces: con el adaptador **neutralizado** (`B = 0`, es
decir el sustrato compartido) y con la fusión aplicada. Devuelve `MergeReport`, que sabe decir
si una fusión es aceptable.

«Antes» no es el adaptador de un solo nodo: comparar contra el mejor nodo mide otra cosa. Si la
fusión no supera al nodo que ya lo hacía muy bien, eso no es una degradación; es que ese nodo era
bueno.

### 3. El criterio es explícito y se puede incumplir

| Constante | Valor | Significado |
| --- | --- | --- |
| `MAX_DEGRADATION` | 0,05 | ninguna tarea puede empeorar más de un 5 % |
| `MIN_IMPROVEMENT` | 0,02 | al menos una tarea debe mejorar un 2 % |

`MergeReport::is_acceptable` es la conjunción. Un informe que no puede fallar no informa.

### 4. Entrenamiento con parada temprana

`lora_train.train_adapter` reserva una fracción para validación, para al llegar la paciencia y
**restaura el mejor estado**, no el último. Un adaptador sobreajustado tiene deltas grandes y
ruidosos, y al promediarlos ese ruido se propaga a todos los nodos. La parada temprana no es una
comodidad: es lo que hace posible fusionar.

## Consecuencias

**Buenas.**

- Una fusión de tareas **compatibles** cumple el criterio con margen: medido, **0,0 % de
  degradación y 44,5 % de mejora** en la mejor tarea.
- Una fusión de tareas **opuestas** se detecta y se rechaza: medido, **87,6 % de degradación** en
  una de ellas. Antes, ese caso se habría aplicado sin avisar.
- El plegado (`fold_into_base`) permite convertir el adaptador en pesos fijos cuando ya no hace
  falta deshacerlo, que es lo que evita arrastrar ocho LoRAs encima del sustrato.

**Malas.**

- **Promediar actualizaciones opuestas las anula.** No es un fallo de la implementación: es lo que
  hace una media. El módulo lo detecta, no lo resuelve. Una fusión por tareas disjuntas de verdad
  necesitaría enrutado por tarea o pesos ortogonales, y eso no está implementado.
- Los pesos de la fusión son un parámetro del llamador. Ponderar por número de muestras es lo
  razonable y no se aplica por defecto porque el módulo no sabe cuántas muestras hay detrás de
  cada estado.
- La evaluación es de error cuadrático sobre tareas sintéticas. Que el error baje no garantiza
  que la generación mejore; eso exige un modelo de lenguaje real.

## Verificación

- `tests/python/test_telomerase_lora.py` — 17 tests: parada temprana, reproducibilidad,
  extracción, inyección atómica (no deja el adaptador a medias), plegado, fusión compatible,
  fusión opuesta rechazada, pesos inválidos.
- Las cifras de arriba salen de ese mismo código, ejecutado en esta máquina.
