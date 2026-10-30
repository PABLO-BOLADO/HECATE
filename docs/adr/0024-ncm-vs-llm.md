# ADR 0024 · La NCM frente a un LLM: qué dice la medición y qué no

- **Estado:** aceptado
- **Fecha:** 2026-10-30
- **Fase:** `v3.5.2` (sin release: ver §Decisión)
- **Cierra:** la pregunta que abrió el proyecto — «¿puede la NCM reemplazar a un LLM en hardware
  heterogéneo?»
- **No implementa:** un ADR decide. Lo que hay que construir después está en §Consecuencias

## Contexto

Tres auditorías anteriores dejaron el terreno preparado:

- `docs/audit/ncm-vs-spec.md` (prompt 43): con tramas de bytes el objetivo **no se repite** (98,1 %
  de tramas únicas; sólo el 1,04 % de las de texto no visto eran aprendibles). El techo del códec
  era del **5,67 %**, y del 8,00 % con toda la capacidad que el diseño admitía.
- `docs/research/04-subword-tokenizer.md` (prompt 44 T1–T3): se cambió la unidad a subpalabras y
  **se quitó el VQ**. Decodificar pasó a ser una búsqueda en tabla, así que la recuperación es la
  precisión de la cabeza.
- `docs/benchmarks/ncm-head-v2-training.md` y `ncm-v2-recovery.md` (T5–T6): la cabeza se entrenó y
  se midió.

La comparación con un LLM **no se había hecho nunca** con datos del mismo corpus. Este ADR la hace
con los dos lados medidos en esta máquina.

## Lo que se midió

### NCM v2 (subpalabras, 4096 tokens)

| Métrica | Valor |
| --- | --- |
| Top-1 bruto en validación | 38,48 % |
| **Top-1 sin el token espacio** | **10,49 %** |
| Línea base unigram (sin espacio) | 6,27 % |
| **Bytes recuperados** (22 documentos) | **18,60 %** |
| Generación libre | arranca bien, **se desvía** |
| Piezas entrenadas | *embedding* + cabeza |
| Piezas **congeladas y aleatorias** | el **transformer** (4 bloques) |
| Latencia | milisegundos (CPU, 4 bloques) |

### LLM (Qwen2.5-0.5B-Instruct Q4_K_M, llama.cpp)

Misma tarea, mismo corte por documento, misma longitud de contexto (200 caracteres de prefijo,
40 de continuación), 15 documentos:

| Métrica | Valor |
| --- | --- |
| **Solapamiento con la referencia** | **24,29 %** |
| Continuaciones **exactas** | **0 de 15** |
| Latencia media | 1 350 ms |
| Piezas entrenadas | el modelo entero, en corpus ajeno |

### La advertencia que hay que poner antes de comparar

**No son la misma métrica.** La NCM mide *aciertos de token* ponderados por bytes; el LLM mide
*solapamiento de caracteres* con una continuación generada. El 24,29 % del LLM y el 18,60 % de la
NCM no se restan. Lo que sí se puede decir:

1. **El LLM no reproduce el texto**: 0 de 15 continuaciones exactas. Su 24,29 % es texto plausible y
   relacionado, no el texto correcto. Un juez de calidad lo puntuaría bien; un test de recuperación,
   no.
2. **La NCM sí intenta reproducir** y acierta un 18,60 % de los bytes alineados. Con un
   transformer **aleatorio** detrás.
3. **La latencia no es comparable** en igualdad: la NCM usa 4 bloques de 32 dimensiones en CPU y el
   LLM 0,5 B parámetros en Q4.

Presentar esto como «la NCM gana» o «el LLM gana» sería mentir con dos números que miden cosas
distintas.

## Decisión

**La NCM no reemplaza a un LLM en esta escala, y tampoco está demostrado que pueda.** Se acepta como
pieza de **compresión y predicción local de bajo coste**, no como motor de lenguaje.

Tres afirmaciones concretas, con su condición:

1. **Como generador de lenguaje: no.** La generación libre se desvía tras el arranque, y el
   componente que aportaría contexto —el transformer— no tiene pesos entrenados. No es un problema
   de la cabeza ni del tokenizador: es que nunca se ha entrenado.
2. **Como predictor local: sí, y ya sirve.** 10,49 % de top-1 sin espacio frente a 6,27 % de línea
   base es una señal real por encima de lo trivial. Es útil donde no cabe un LLM: un nodo de 32
   dimensiones y 4 bloques ocupa kilobytes.
3. **Como arquitectura del producto: no se decide aquí.** El experimento mide un transformador
   **aleatorio**, así que el techo observado no es el de la NCM: es el de la NCM *sin entrenar el
   transformer*. Confundir ambas cosas sería el error que este proyecto lleva tres auditorías
   evitando.

**No se sube la versión ni se crea tag.** El criterio del ticket 8 era «release sólo si top-1 ≥
30 %», y el 30 % bruto se cumple pero es un artefacto: lo alcanza un predictor constante de
espacios. Publicar un release con esa cifra sería usar un umbral que ya sabemos que miente.

### Condiciones de reapertura

Este ADR se reabre si ocurre **cualquiera** de estas:

1. ~~**Se entrena el fragmento** (no sólo el embedding).~~ **CUMPLIDA EL 2026-10-30, Y NO BASTÓ.**
   Ver [`docs/benchmarks/ncm-transformer-training.md`](../benchmarks/ncm-transformer-training.md): se
   descongeló el fragmento entero (`SubwordNcmConfig(entrenar_fragmento=True)`) y se entrenó con
   objetivo causal. El `top1_sin_espacio` en texto no visto **bajó de 12,34 % a 8,47 %**: entrenar
   el transformer lo hace **peor** que dejarlo aleatorio, por sobreajuste (la pérdida de validación
   toca fondo en la época 8 y luego sube mientras la de train sigue bajando). La decisión de este
   ADR no cambia; sí cambia su fundamento, que ya no es «nadie lo ha probado» sino «se probó y no
   alcanza».
2. **El top-1 sin espacio supera el 20 %** con el fragmento congelado. Medido el 2026-10-30 con el
   evaluador nuevo: **12,34 %** (protocolo sobre documentos completos; ver el aviso de protocolo en
   el documento de benchmark). Sigue sin superarse.
3. **Se dispone de 100× más corpus.** El prompt 41 ya midió que el volumen de texto manda sobre el
   tamaño del libro de códigos; con 899 KB no se ha podido separar ambas variables. **Sigue siendo
   la condición más informativa**: el sobreajuste del prompt 45 apunta a volumen, no a arquitectura.
4. **Cambia el hardware objetivo**: si aparece un acelerador donde entrenar el transformer sea
   barato, la comparación de coste con un LLM cambia por completo.

## Consecuencias

- **`docs/targets.md` §2.3** pasa a publicar `top1_sin_espacio` como la métrica de calidad de la NCM,
  no el top-1 bruto ni la recuperación de bytes.
- **El siguiente trabajo no es de cabeza ni de tokenizador**: es entrenar `NcmLayerFragment`. Todo lo
  demás ya está medido y esperando.
- **La cadena queda reproducible de punta a punta**: `train-ncm-tokenizer.py` →
  `train-ncm-head-v2.py` → `evaluate-ncm-v2.py`, cada paso con su documento y sus cifras.
- **Lo que no se toca**: el harness adaptativo (`docs/architecture/ncm-harness.md`) sigue siendo
  correcto y sigue estando por encima de un modelo que no genera. No es su problema.

## Alternativas consideradas

| Alternativa | Por qué no |
| --- | --- |
| Declarar la NCM inviable y archivar | El experimento mide un transformer **sin entrenar**. Archivar por eso sería archivar por una pieza que nadie ha probado a entrenar |
| Declarar victoria con el 38,48 % bruto | Lo alcanza un predictor constante de espacios (34,81 %). Sería un falso positivo |
| Comparar con el LLM por latencia | No es el mismo trabajo: 4 bloques de 32 dimensiones en CPU frente a 0,5 B en Q4. La latencia mide el montaje, no la arquitectura |
| Volver al códec de bytes con un libro más grande | Ya medido y descartado: de 15 a 48 bits compra 1,88 % → 8,00 % y satura (`ncm-vs-spec.md` §4) |
