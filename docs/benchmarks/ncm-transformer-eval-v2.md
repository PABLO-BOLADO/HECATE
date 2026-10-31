# La puerta de la NCM, aplicada: evaluación de la matriz reducida

> Ticket 4 del prompt 46. Cierra la pregunta que dejó abierta
> [`ncm-transformer-small.md`](ncm-transformer-small.md), que es donde están las curvas y el detalle
> de cada corrida. Este documento **sólo aplica la puerta** y decide qué se hace con el resto del
> plan.
>
> Reproducible: `bash scripts/p46-matriz.sh` (cuatro corridas, 30 épocas, manifiesto fijo).

## 1. La pregunta y la regla

El ticket fija una regla antes de ver ningún número:

> Si reducir arquitectura **y** ampliar corpus no baten al fragmento congelado, la NCM no es viable
> como generador de lenguaje.

La referencia no es el prompt 45, que comparaba sobre un reparto que se movía al escribir
documentación. Es **A**, el fragmento congelado medido sobre el manifiesto fijo
(`examples/ncm-corpus-split.json`): **10,19 %** de `top1_sin_espacio`.

El umbral operativo del ticket es **15 %**. Las dos palancas se prueban por separado para poder
atribuir el efecto a una sola variable cada vez.

## 2. Los cuatro números

| | Qué cambia respecto de la anterior | `top1_sin_espacio` | Δ vs A | ¿≥ 15 %? |
| --- | --- | --- | --- | --- |
| **A** congelado, 32 dim, 4 bloques | — (referencia) | **10,19 %** | — | ❌ |
| **B** entrenado, 32 dim, 4 bloques | sólo `requires_grad` | 9,32 % | **−0,87** | ❌ |
| **C** entrenado, 20 dim, 1 bloque, dropout + wd | **arquitectura** | 9,44 % | **−0,75** | ❌ |
| **D** C + 3 MB de corpus externo | **corpus** | **3,72 %** | **−6,47** | ❌ |

Datos completos (parámetros, tokens, pérdidas, brechas) en
[`ncm-transformer-small.md`](ncm-transformer-small.md) §3 y §5.

## 3. Lo que dice cada fila

**B — entrenar no transfiere, y destruye.** El fragmento entrenado memoriza 5,2 puntos más de train
(19,17 % frente a 13,97 %) y **pierde** 0,87 en texto no visto. La brecha train-validación se
multiplica por 2,6, de +3,78 a +9,85, y el mejor checkpoint es la época **8 de 30**. Es sobreajuste
clásico, y coincide con el diagnóstico del prompt 45 medido ahora sin que el holdout se mueva.

**C — recortar arquitectura destruye señal.** Diez veces menos parámetros, el mejor control de
sobreajuste de la matriz (+3,23 frente a +9,85) y **tres cuartos de punto menos de precisión**. La
regularización funciona y no basta: no era un problema de exceso de capacidad, y la palanca de la
arquitectura queda agotada en las dos direcciones (ni más capacidad ni menos).

**D — ampliar el corpus hace daño.** La pérdida de *train* baja (3,356 → 3,168) y la de validación
**sube** (3,975 → 4,516). Las 30 épocas corren enteras y la curva **se estabiliza**: no hay
divergencia, hay **estancamiento** en la distribución equivocada. La memorización de los documentos
del repositorio cae a 5,36 %: el modelo dejó de ajustarlos porque está ajustando Wikipedia y código
Rust, que entraron **sólo** en train. Es el mejor control de sobreajuste de la matriz (brecha +1,64)
y también el peor resultado de todos: la regularización y el volumen juntos reducen la brecha
**sin que el modelo aprenda lo que se le pregunta**.

## 4. El veredicto

**La puerta no se cruza, y no por poco.** El mejor número de toda la matriz lo da el fragmento
**congelado y aleatorio**. Las dos palancas del ticket mueven la aguja en la dirección contraria:
−0,75 puntos la arquitectura, −5,72 el corpus. Faltan 4,81 puntos para el umbral desde la referencia
y 11,28 desde la mejor alternativa.

Por tanto se declara, con los datos de esta matriz:

1. **La NCM no es viable como generador de lenguaje** dentro del diseño actual. No queda palanca sin
   medir: la unidad ya se cambió (bytes → subpalabras, prompt 44), la cabeza se entrenó (v3.5.2), el
   transformer se descongeló (prompt 45), la arquitectura se recortó 10× y el corpus se multiplicó
   por 5,3.
2. **Las fases B y C del prompt 45 quedan bloqueadas, no aplazadas.** La cabeza de borrador
   (`draft.py`) y MHA2MLA existían para **acelerar un modelo que predice**. Con 10,16 % de top-1 y
   sin señal de que entrenar ayude, no hay nada que acelerar: implementarlas sería justificar el
   trabajo con la existencia del trabajo.
3. **No hay release.** El criterio era condicional a que la fase A desbloqueara B y C. No los
   desbloquea.

Decisión, opciones descartadas y condición de reapertura:
[ADR 0025](../adr/0025-ncm-final-decision.md).

## 5. Los límites de este veredicto

Se declaran aquí y viajan con el número, para que nadie los descubra citándolo:

1. **Una sola semilla por celda.** B (−0,87) y C (−0,75) están cerca del ruido plausible de una
   semilla con 30 épocas y ventanas solapadas, y de hecho **el orden entre B y C se invirtió**
   respecto de una primera pasada sobre un manifiesto anterior. Lo robusto es la **dirección** —las
   dos entrenadas quedan por debajo del congelado— y, sobre todo, D: **7,26 puntos no son ruido**.
2. **Ninguna corrida «converge»** según el criterio del prompt 45 (bajar 30 % la pérdida de
   validación y estabilizarse). A y C sí se estabilizan (0,20 % y 0,14 % de variación en las últimas
   cinco épocas); lo que no bajan es el 30 %. El criterio hay que revisarlo **antes** de la próxima
   matriz, no después de ver los números.
3. **El corpus externo son 3 MB, no 100×.** La condición de reapertura de ADR 0024 pedía dos órdenes
   de magnitud. Aquí hubo una multiplicación de 5,3× y **empeoró**. No se puede extrapolar qué
   pasaría con 100×; sí se puede decir que la primera ampliación, hecha según el ticket, fue dañina.
4. **La tarea sigue siendo causal sobre documentos del repositorio.** El modelo no se ha evaluado
   como compresor de bytes, que es el uso que el ADR 0025 le asigna: ahí la métrica no es el top-1.
5. **El corpus externo se añadió sólo a train y el reparto de validación no cambió**, así que la
   métrica es comparable; lo que no es idéntico es el texto de train de cada celda, porque se editó
   documentación a mitad del prompt (los siete documentos afectados están todos en `train`).

## 6. Qué queda en el árbol

| Artefacto | Estado |
| --- | --- |
| `scripts/train-ncm-transformer.py` con `--externo`, `--dropout`, `--weight-decay`, `--freeze-fragment` | se queda: es el banco reproducible |
| `scripts/build-corpus-externo.py` | se queda: reconstruye el corpus de D |
| `scripts/build-corpus-split.py` + `examples/ncm-corpus-split.json` | se queda: el manifiesto fijo es la base de cualquier comparación futura |
| Checkpoints `data/p46-*.pt` | no versionados (`/data/` está ignorado) |
| `python/hecate/ncm_transformer/` | se queda como código de investigación, rebautizado en ADR 0025 |
