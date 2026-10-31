# ADR 0025 · Decisión final sobre la NCM: orquestador de LLMs con la NCM como compresor de bytes

- **Estado:** aceptado
- **Fecha:** 2026-10-30
- **Fase:** `v3.6.1` (sin release: ver §Consecuencias)
- **Ontología sustituida el 2026-10-31:** el [ADR 0026](0026-pluricellular-ontology.md) reemplaza la
  frase «HECATE es un orquestador de LLMs» por «HECATE es un organismo pluricelular; el orquestador
  es un órgano». **La decisión sobre la NCM no cambia**: sigue siendo un compresor de bytes y su
  reapertura sigue siendo la de §Condiciones de reapertura. Lo que deja de ser correcto es citar este
  ADR para definir el producto como un router.
- **Cierra:** la línea de investigación abierta en [ADR 0020](0020-ncm-decision.md) y continuada en
  [ADR 0024](0024-ncm-vs-llm.md): «¿puede la NCM generar lenguaje?»
- **No implementa:** un ADR decide. Lo que hay que construir después está en §Consecuencias

## Contexto

Cinco auditorías, cada una cambiando una cosa distinta, y todas medidas sobre el mismo instrumento
(`top1_sin_espacio`, que ignora el token espacio porque un predictor constante de espacios saca
34,81 % de top-1 bruto sin aprender nada):

| Prompt | Qué se cambió | Resultado |
| --- | --- | --- |
| 43 | — (tramas de bytes) | el objetivo **no se repite**: 1,04 % de tramas de texto no visto eran aprendibles. Techo del códec, 5,67 % |
| 44 | la **unidad**: bytes → subpalabras de 4096 | decodificar pasa a ser búsqueda en tabla; recuperación = precisión de la cabeza |
| 45 | **entrenar** el transformer (antes congelado) | 10,70 % → 8,89 % (32 dim) y 10,10 % (64 dim): entrenar **empeora** |
| 46 · T1 | **fijar el holdout** por hash de la ruta del documento | el reparto dinámico no era una medida; con reparto fijo, la referencia es 10,19 % |
| 46 · T3 | **reducir** arquitectura 10× + regularizar | 9,44 %: la brecha baja de +9,85 a +3,23 y el modelo empeora igual |
| 46 · T4 | **ampliar** el corpus 5,3× (Wikipedia + Rust) | **3,72 %**: sin divergencia, estancado en la distribución equivocada |

Detalle, curvas y límites en
[`docs/benchmarks/ncm-transformer-small.md`](../benchmarks/ncm-transformer-small.md) y
[`docs/benchmarks/ncm-transformer-eval-v2.md`](../benchmarks/ncm-transformer-eval-v2.md).

**El dato que decide:** el mejor número de la matriz completa lo da el fragmento **congelado y
aleatorio**, sin entrenar. Las dos palancas que quedaban —arquitectura y corpus— no sólo no cruzan
el umbral del 15 %: lo alejan. Y la ampliación de corpus, que era la condición de reapertura más
informativa de ADR 0024, no fue neutra: **hizo daño**, porque el texto externo entró sólo en train y
el modelo aprendió a predecir Wikipedia en vez de los documentos que se evalúan.

## Opciones consideradas

### A · Pivotar: HECATE es un orquestador de LLMs y la NCM es un compresor de bytes

Lo que el sistema **ya hace** y está medido: repartir capas entre nodos heterogéneos
(`halda.md`), elegir backend por nodo ([ADR 0004](0004-backend-federation.md)), reclutar
especialistas por skill ([ADR 0016](0016-skill-moe-routing.md)), reenviar a un par con verificación
previa ([ADR 0019](0019-peer-verification-and-aggregation.md)), sobrevivir a un salto caído
([ADR 0022](0022-pipeline-failover.md)), fusionar adaptadores LoRA con informe por tarea
([ADR 0006](0006-telomerase.md)). Y lo que se añadió en este mismo prompt: ODAR y el catálogo de
expertos.

La NCM deja de ser el motor de lenguaje que el proyecto soñó y pasa a ser lo que **sí** demuestra
ser: un códec de bytes y un predictor local de bajo coste. Sus números en ese papel no son
vergonzosos — kilobytes de modelo, milisegundos en CPU— y no compiten con un LLM porque hacen otro
trabajo.

**Coste:** renombrar `ncm_transformer` como `subword_codec` y reescribir la promesa del README, que
lleva tres versiones sugiriendo que la NCM sustituye a un LLM. Es trabajo de documentación, no de
código.

### B · Seguir intentando con otro corpus

**Descartada.** Es la opción que el prompt 46 acaba de ejecutar, y con el diseño correcto (sólo
train, mismo tokenizador, misma arquitectura, misma tarea). El resultado fue −6,47 puntos, y con la
mejor brecha de la matriz: el modelo se estabilizó prediciendo el dominio equivocado. Repetirla con
más volumen sin cambiar el mecanismo que la hizo fallar —train y evaluación de distribuciones
distintas— sería cambiar el número de la tirada, no el dado.

Queda una variante legítima y **no probada**: corpus externo *con su propia fracción de validación*,
de forma que el modelo aprenda y se evalúe sobre la misma mezcla. Eso ya no es «la NCM con más
texto»: es otro experimento, con otra pregunta, y su resultado no reabriría esta decisión por sí
solo.

### C · Congelar la NCM como código de investigación y centrar el producto en el orquestador

Es la opción A sin el renombrado: dejar los módulos donde están, marcar la línea como cerrada y no
volver. **Descartada por incompleta.** El código de la NCM se usa: el arnés adaptativo
(`docs/architecture/ncm-harness.md`) elige entre modelos con él y está por encima de un modelo que
no genera. Dejar el nombre `ncm_transformer` para algo que no es un transformer de lenguaje es
exactamente el tipo de deuda que este proyecto lleva cinco auditorías pagando.

### D · Declarar la NCM inviable y borrarla

**Descartada.** El códec de subpalabras es una pieza real y medida: decodificar es una búsqueda en
tabla, la recuperación de bytes está publicada (18,60 %) y el coste es de kilobytes. Borrar lo que
funciona porque otra cosa que se le pedía no funciona es tirar el instrumento con la hipótesis.

## Decisión

**HECATE es un orquestador de LLMs.** La NCM se reclasifica como **compresor de bytes y predictor
local de bajo coste**, no como generador de lenguaje. Cuatro afirmaciones comprobables:

1. **El README y el `llms.txt` dejan de prometer que la NCM sustituye a un LLM.** Se sustituye por
   la frase que los datos sostienen: HECATE reparte trabajo entre modelos y máquinas que ya existen,
   y usa la NCM donde no cabe un modelo.
2. **`python/hecate/ncm_transformer/` se renombra a `python/hecate/subword_codec/`** en el momento
   en que se toque por otro motivo; no se hace un renombrado masivo para celebrar este ADR. Lo que
   **sí** se hace ahora es corregir la documentación que lo describe como generador.
3. **La NCM no entra en la ruta de inferencia como motor.** Entra, si acaso, como códec y como
   estimador de coste local. El arnés adaptativo sigue siendo correcto y no se toca.
4. **Las fases B y C del prompt 45 quedan canceladas**, no aplazadas: `draft.py` (cabeza de
   borrador) y MHA2MLA existían para acelerar un modelo que predice. Con 10,19 % de top-1 y sin
   señal de que entrenar ayude, no hay nada que acelerar.

**No se sube la versión ni se crea tag.** La release era condicional a que la fase A desbloqueara B y
C. No los desbloquea: `v3.6.1` es una versión de documentación y de router, no de la NCM.

### Condiciones de reapertura

La decisión se reabre si ocurre **cualquiera** de estas, y sólo entonces:

1. **Un corpus externo con su propia validación** bate los 10,19 % del fragmento congelado. Es la
   variante que este ADR declara no probada (§Opciones, B).
2. **Se mide la NCM como compresor** —bits por byte frente a `zstd`, sobre los mismos documentos— y
   pierde. Entonces también se cierra ese papel, y la NCM pasa a ser histórico.
3. **Aparece un acelerador** donde entrenar el transformer sea barato: cambia el coste de la
   comparación, no su conclusión, pero hay que volver a medirla.

No se reabre por «probar otra arquitectura». Se probaron dos, en las dos direcciones, y la grande
sobreajusta mientras la pequeña no aprende.

## Consecuencias

- **`docs/targets.md` §2.3.bis** deja de estar «abierta con instrumento» y pasa a **cerrada con
  veredicto negativo**, publicando la matriz de cuatro celdas.
- **[ADR 0020](0020-ncm-decision.md) queda sustituido** por este. Aquél aplazaba el entrenamiento con
  tres condiciones; las tres se han ejecutado y ninguna dio un resultado positivo.
- **El trabajo de este prompt que sí vale**: ODAR baja el arrepentimiento 6,7 % y sube la calidad por
  coste 6,3 % frente a EWMA con la misma ventana y la misma exploración
  ([`odar-ab.md`](../benchmarks/odar-ab.md)), y el `ExpertCatalog` es la tabla que el router necesita
  para resolver pesos que no están en el nodo
  ([`expert-catalog.md`](../architecture/expert-catalog.md)). Ambas cosas son independientes del
  transformer y se quedan.
- **El banco de medida se queda entero**: manifiesto fijo, corpus externo reproducible, dropout,
  weight decay y línea base congelada explícita. Si alguien reabre la decisión, el instrumento ya
  está y las cifras son comparables.
- **Lo que este ADR no sabe**: si 100× de corpus (en vez de 5,3×) cambiaría algo. No se ha medido y
  no se va a medir con este diseño, porque el mecanismo que hizo fallar la ampliación —train de una
  distribución, evaluación de otra— no depende del volumen: la corrida con más texto terminó con la
  **menor** brecha train-validación de toda la matriz (+1,64) y la **peor** precisión (3,72 %).
