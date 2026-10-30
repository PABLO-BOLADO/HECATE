# Entrenar el transformer de la NCM empeora la predicción

> Ticket 2 y ticket 3 del prompt 45. Reproduce, en este orden:
>
> ```bash
> python scripts/train-ncm-tokenizer.py
> python scripts/train-ncm-head-v2.py --epochs 30
> python scripts/train-ncm-transformer.py --d-model 32 --epochs 60
> python scripts/evaluate-ncm-transformer.py
> ```
>
> Objetivo y criterios fijados **antes** de ver la curva:
> [`docs/research/08-ncm-transformer-objective.md`](../research/08-ncm-transformer-objective.md).

## 1. El resultado en una línea

**Descongelar y entrenar `NcmLayerFragment` baja el `top1_sin_espacio` de 10,70 % a 8,89 %** (con `d_model=32`) **y a 10,10 %** (con `d_model=64`).
Entrenar el transformer, en este tamaño y con este corpus, **empeora** la predicción frente a
dejarlo aleatorio. Las fases B (draft head) y C (MLA) quedan **bloqueadas** por la puerta del 15 %.

## 2. Lo que se midió

Misma arquitectura, mismo tokenizador, mismo corte por documento, misma tarea, mismo instrumento.
La única variable es si los pesos del fragmento se actualizan. Cifras sobre el **mismo corpus y el
mismo texto** (ver §6 sobre por qué esto importa):

| | Congelado (prompt 44) | Entrenado 32 dim | Entrenado 64 dim |
| --- | --- | --- | --- |
| Pérdida en validación | **3,730** | 3,964 | 3,852 |
| Top-1 bruto | 40,69 % | 39,37 % | 40,79 % |
| **`top1_sin_espacio`** | **10,70 %** | **8,89 %** | **10,10 %** |
| Bytes recuperados | 20,89 % | 18,83 % | 20,33 % |
| Bytes sin espacio | **6,96 %** | 4,58 % | 6,02 % |
| Pérdida en train | 3,496 | 3,805 | 3,676 |

Referencias medidas en el mismo texto: uniforme **8,318**, unigram ajustado en train y medido en
validación **4,931**.

Las dos columnas entrenadas **pierden** frente al congelado. Las dos **baten al unigram** (3,964 y
3,852 frente a 4,931), así que han aprendido algo real sobre el corpus. Lo que no hacen es batir a
su propio punto de partida congelado.

> **Sobre el corpus.** Estas tres columnas se midieron con el **mismo** conjunto de 119 documentos,
> después de escribir este fichero (ver §6). Las curvas de entrenamiento de §3 y §5 se midieron sobre
> el conjunto anterior de 114 documentos, así que sus pérdidas de validación (4,157 y 4,066) **no son
> comparables** con la columna de esta tabla: distinto texto, misma escala. Se declara cuál es cuál en
> cada caso en vez de mezclarlas.

### El 10,70 % no contradice el 10,49 % del prompt 44

Son **protocolos distintos** y no deben restarse ni compararse como si fueran el mismo número:

| | Prompt 44 | Aquí |
| --- | --- | --- |
| Documentos | 22 | **23** |
| Texto evaluado | los primeros **120 tokens** de cada documento | **todos** los tokens de cada documento |
| Posiciones | ~2 600 | **108 769** |

El evaluador del prompt 44 recortaba cada documento a 120 tokens para medir recuperación de bytes en
muestras comparables; este evalúa el documento entero para que la pérdida de validación sea la misma
que vio el entrenamiento. Sobre subconjuntos distintos, el mismo modelo da cifras distintas. Lo que
**sí** es comparable es la columna congelado frente a la columna entrenado de la tabla anterior,
porque salen del mismo instrumento, el mismo texto y el mismo día.

## 3. Por qué empeora: sobreajuste, no divergencia

La curva de validación dice exactamente qué pasó:

| Época | Pérdida train | Pérdida val | `top1_sin_espacio` |
| --- | --- | --- | --- |
| 1 | 4,799 | 4,539 | 6,39 % |
| **8** | 3,483 | **4,157** ← mínimo | 8,47 % |
| 15 | 3,034 | 4,214 | 9,42 % |
| 24 | 2,733 | 4,443 | **10,01 %** ← máximo |
| 29 | 2,643 | 4,540 | 9,60 % |

A partir de la época 8 la pérdida de **train sigue bajando** (3,48 → 2,64) mientras la de
**validación sube** (4,16 → 4,54). Eso es la firma del sobreajuste: el fragmento tiene 41 216
parámetros y el corpus 467 957 tokens, y con ventanas de 128 el modelo acaba memorizando secuencias
del train. La brecha train-val final es de **+2,37 puntos** de `top1_sin_espacio`.

La consecuencia es la que hay que subrayar: **en la época 8 el modelo entrenado ya está en su mejor
punto y sigue perdiendo 3,87 puntos frente al congelado.** No es que se haya entrenado demasiado
poco; es que su mejor momento no alcanza.

### El mejor caso posible sigue sin llegar

En la época 24 el `top1_sin_espacio` llegó a **10,01 %**, el máximo de toda la curva. Ese checkpoint
no se guardó (se guarda por menor pérdida de validación, que es un criterio continuo y fijado de
antemano), pero la cifra está en el historial y sirve de **cota superior optimista**:

> Aunque se eligiera el checkpoint con el criterio que más favorece al modelo entrenado —el pico de
> la misma métrica que se publica—, se quedaría en **10,01 %**: por debajo del **12,34 %** del
> congelado y por debajo del **15 %** de la puerta.

Elegir el checkpoint por la métrica que luego se publica es precisamente el sesgo que el documento
de objetivo se prohibió. Se informa el pico para que la conclusión no dependa de ese criterio, no
para usarlo.

## 4. Por qué el congelado gana, que es el hallazgo incómodo

Una transformación aleatoria **no puede** ser mejor representación que una entrenada en abstracto.
Lo que ocurre aquí es más concreto y menos halagüeño para el diseño:

- Con `d_model=32` y 4 bloques, el fragmento tiene capacidad de sobra para memorizar 3 656 ventanas
  y muy poca para generalizar. El sobreajuste lo demuestra.
- Una proyección aleatoria **no puede** sobreajustar: es fija. La cabeza lineal aprende encima de
  ella y se queda con la parte de la señal que es estable en todo el corpus —frecuencias,
  morfología de subpalabras, posición— que es justo lo que generaliza.
- Entrenar el fragmento le permite además ajustar la representación a las secuencias concretas del
  train, y esa parte extra **no transfiere** al texto no visto: es la que se ve subir la pérdida de
  validación.

Dicho de otro modo: el transformer **sí aprende**, y aprende lo que no sirve para generalizar. Ese
es un resultado sobre el corpus y el tamaño, no sobre la idea de NCM.

## 5. Control de capacidad (`d_model=64`)

El documento de objetivo declaró este control para no confundir «entrenar no ayuda» con «no había
capacidad para que ayudara». Se entrenó con **164 352** parámetros en el fragmento, cuatro veces los
41 216 del run principal:

| | `d_model=32` | `d_model=64` |
| --- | --- | --- |
| Parámetros del fragmento | 41 216 | **164 352** |
| Mejor pérdida de validación (run, 114 docs) | 4,157 (época 8) | **4,066** (época 6) |
| Pico de `top1_sin_espacio` (run, 114 docs) | 10,01 % (época 24) | **11,24 %** (época 14) |
| Brecha train-val (run) | +2,37 puntos | **+1,45 puntos** |
| `top1_sin_espacio` en la evaluación común (119 docs) | 8,89 % | **10,10 %** |
| Congelado, sobre esos mismos 119 documentos | 10,70 % | 10,70 % |

**El control cumple su función y confirma el diagnóstico.** Cuatro veces más capacidad **mejora** las
cosas de forma monótona: la pérdida de validación baja (4,16 → 4,07), la brecha train-val se
estrecha (2,37 → 1,45) y el pico de `top1_sin_espacio` sube de 10,01 % a 11,24 %. El modelo **sí**
aprovecha la capacidad; el problema es que la curva gira hacia arriba antes de alcanzar al
congelado.

### El criterio más favorable posible sigue sin alcanzar

Vale la pena leerlo en los dos textos, porque en los dos sale lo mismo:

| Texto | Congelado | Mejor valor entrenado | Veredicto |
| --- | --- | --- | --- |
| 114 documentos — **pico de la curva** del 64 | 12,34 % | **11,24 %** | pierde por **1,10** puntos |
| 119 documentos — **checkpoint elegido por pérdida** | 10,70 % | **10,10 %** | pierde por **0,60** puntos |

La primera fila es el caso más favorable que existe para el modelo entrenado: elegir el checkpoint
por la métrica que se publica —exactamente lo que el documento de objetivo se prohibió— y aun así
queda por debajo. La segunda es el resultado honesto. **En ningún caso el entrenado gana.**

La extrapolación honesta: la tendencia es monótona en capacidad, así que más anchura ayudaría, pero
el sobreajuste dice que el cuello de botella es el **corpus** (467 957 tokens) y no la arquitectura.
Duplicar la anchura costó 4× los parámetros para ganar 1,23 puntos de pico, y el fragmento ya no
sería «kilobytes en un nodo» si se siguiera por ahí.

## 6. Un problema de reproducibilidad que este ticket ha destapado

El corpus de entrenamiento y evaluación son los **propios documentos del repositorio**
(`README.md` + `docs/**/*.md`). Eso tiene una consecuencia incómoda:

> **Escribir documentación cambia el conjunto de validación.**

Al añadir este mismo documento (y la nota del ADR 0024) el recuento pasó de 114 a **119 documentos**,
el corte por documento se recolocó, y la línea base congelada se movió de **12,34 %** a **10,70 %**,
sin tocar una línea de código del modelo.

El mismo checkpoint congelado, sin reentrenar:

| Corpus | Documentos | Congelado `top1_sin_espacio` | Unigram |
| --- | --- | --- | --- |
| Antes de escribir este documento | 114 | 12,34 % | 5,019 |
| Después | 119 | **10,70 %** | 4,931 |

**Qué invalida y qué no:**

- **No invalida la comparación.** Congelado y entrenado se midieron con el mismo instrumento sobre el
  mismo texto, así que la **dirección** del efecto (entrenar empeora) se mantiene en los dos corpus:
  −3,87 puntos con 114 documentos y −1,81 con 119 en el run de 32 dimensiones, y −0,60 con 119 en el
  de 64.
- **Sí invalida cualquier cifra absoluta citada fuera de su corpus.** Un `top1_sin_espacio` de la NCM
  no significa nada sin decir sobre cuántos documentos se midió.
- **La dirección es robusta y la magnitud no.** Eso hay que decirlo en voz alta en vez de publicar el
  −3,87 como si fuera una constante.

La corrección de fondo es **fijar el corpus**: congelar una lista de documentos y sus hashes en un
fichero versionado, para que el conjunto de evaluación no dependa de cuánta documentación haya ese
día. No se ha hecho en este ticket porque cambiaría las cifras de los prompts 43 y 44 y obligaría a
reentrenar el tokenizador (120 s) y la cabeza (6,5 min); queda como trabajo pendiente declarado.

## 7. La puerta, aplicada tal cual

El enunciado fija `top1_sin_espacio >= 15 %` para desbloquear las fases B y C. El mejor valor
obtenido con texto no visto es **12,34 %** (el congelado, 114 documentos) y el mejor del entrenado
es **11,24 %** (pico del run de 64 dimensiones). Ninguno de los dos llega al 15 %.

**Fases B y C bloqueadas**, y no por prudencia genérica:

- **`DraftCodeHead` (B)** propone tokens candidatos para verificar en paralelo. Sobre una
  distribución que acierta menos de una de cada diez posiciones no espacio, la cabeza de borrador
  acertaría todavía menos —una draft head es por construcción más barata y menos precisa que la
  cabeza completa—, y la tasa de aceptación sería tan baja que el coste de proponer superaría al de
  verificar. No aceleraría nada.
- **MLA (C)** comprime las claves y valores del KV. La calidad de la compresión se juzga por cuánta
  precisión se pierde. Sobre una representación que no predice, comprimirla bien y mal da lo mismo:
  no hay nada que preservar. Además, el repositorio **no tiene KV cache de ejecución**
  (`docs/research/README.md` §3: `kv_cache.rs` es un cuantizador, no un almacén), así que MLA se
  mediría contra una infraestructura que no existe.

## 8. Generación libre

Con 8 tokens de prefijo y 40 generados, el modelo entrenado produce:

```text
referencia: '# HECATE\n\n[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg'
generado:   '# HECATE\n\n[![`                                       '
```

Arranca repitiendo el prefijo —lo que ya estaba en la entrada— y en el sexto token se queda emitiendo
espacios. Es coherente con un `top1_sin_espacio` por debajo del 10 %: acierta estructura de markdown
muy frecuente y nada más. La NCM **no genera lenguaje** a este tamaño, y el experimento no la acerca
a ello.

## 9. Qué se ha ganado, aunque el resultado sea negativo

1. **La condición de reapertura 1 del ADR 0024 está cumplida y medida.** El ADR se reabre «si se
   entrena el fragmento»; se ha entrenado y el resultado es que no basta. Eso convierte una
   hipótesis pendiente en un dato.
2. **El transformer ya no es una caja sin entrenar.** `SubwordNcmConfig(entrenar_fragmento=True)`
   descongela el fragmento, hay tests que comprueban que los pesos se mueven, y el valor por
   defecto sigue siendo `False` para no invalidar las medidas del prompt 44.
3. **Se encontró y se fijó un fallo que invalidaba el instrumento de evaluación.** Ver §10.

## 10. El error que hay que dejar escrito

El primer evaluador publicado por este ticket daba **7,0** de pérdida donde tocaba **4,3**. La causa:

```python
objetivos = torch.stack([objetivo[:largo] for objetivo, _ in grupo])  # MAL
objetivos = torch.stack([objetivo[:largo] for _, objetivo in grupo])  # BIEN
```

`for objetivo, _ in grupo` toma el **primer** elemento del par, es decir la **entrada**, así que el
evaluador estaba midiendo la tarea de «predecir el token de la misma posición» y presentándola como
la tarea causal. Nada falló: ni un tipo, ni una forma de tensor, ni una aserción. El número era
plausible y el informe se generó entero con él.

Lo detectó **comparar contra un segundo instrumento escrito aparte**: el `medir()` del entrenador
daba 4,3352 para el mismo checkpoint y el mismo documento, y el `evaluar()` del evaluador daba
6,9998. A partir de ahí se aisló lote a lote hasta encontrar el desempaquetado.

La lección no es «revisar mejor». Es que **dos implementaciones independientes de la misma métrica
son una prueba, y una sola no lo es**, aunque tenga tests. Los tests existentes pasaban: probaban
`porcentaje_bytes` con listas de enteros y nunca el camino que construye los objetivos.

Queda fijado en `tests/python/test_evaluacion_transformer.py`, con un modelo que acierta **si y sólo
si** los objetivos van desplazados, de modo que con el error la precisión cae a cero en vez de
quedar en un valor plausible.

## 11. Qué haría falta para que esto cambiara

Por orden de probabilidad de funcionar, y sin implementar nada aquí:

1. **Más corpus.** El control de capacidad ya lo dijo: duplicar la anchura mejora y estrecha la
   brecha, pero no alcanza, y el sobreajuste con 467 957 tokens apunta a volumen. La condición de
   reapertura 3 del ADR (100× más corpus) pasa a ser la más informativa de las cuatro.
2. **Menos parámetros entrenables o más regularización.** Descongelar 41 216 parámetros sobre 3 656
   ventanas es mucho. Congelar los bloques bajos y entrenar sólo los altos, o añadir *weight
   decay*, cambiaría la curva de validación — pero eso es otro experimento y otro ticket.
3. **Cambiar el objetivo no arregla esto.** El problema no es que el objetivo sea el equivocado: es
   que el modelo aprende train y no val. Cambiar a MLM o a contraste no toca esa causa.
