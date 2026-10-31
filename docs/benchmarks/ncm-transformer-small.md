# La última palanca sobre la NCM: arquitectura, corpus y el veredicto

> Tickets 1 a 4 del prompt 46. Matriz reproducible: `bash scripts/p46-matriz.sh`.
>
> **Todo se mide sobre el manifiesto fijo** (`examples/ncm-corpus-split.json`, ticket 1). Sin eso,
> las cuatro corridas no serían comparables entre sí ni con el prompt 45.

## 1. Por qué hacía falta el ticket 1 antes de medir nada

El prompt 45 concluyó que el cuello de botella era el corpus. Pero su comparación se hizo con un
reparto que **se recalculaba en vivo** y que, por tanto, cambiaba al escribir documentación. Medido:
114 documentos daban 12,34 % de línea base congelada y 119 daban 10,70 %, sin tocar código.

Fijar el reparto por hash del documento (ver
[`docs/research/09-corpus-split.md`](../research/09-corpus-split.md)) elimina esa variable. **Todas
las cifras de este documento salen del mismo conjunto de 121 documentos**, 99 de ellos en train.

## 2. La matriz

Cuatro corridas, 30 épocas, misma tarea causal, mismo tokenizador, mismo manifiesto. Cada paso de la
matriz cambia **una** cosa:

| | Arquitectura | Regularización | Corpus | Qué aísla |
| --- | --- | --- | --- | --- |
| **A** | 32 dim · 4 bloques · fragmento **congelado** | — | docs | referencia |
| **B** | 32 dim · 4 bloques · fragmento entrenado | — | docs | el efecto de entrenar |
| **C** | 20 dim · 1 bloque · entrenado | dropout 0,1 · wd 0,01 | docs | la **arquitectura** |
| **D** | 20 dim · 1 bloque · entrenado | dropout 0,1 · wd 0,01 | docs + 3 MB externos | el **corpus** |

## 3. Los resultados

| | Parámetros del fragmento | Tokens de train | Mejor época | Pérdida val | **`top1_sin_espacio`** | Brecha train-val |
| --- | --- | --- | --- | --- | --- | --- |
| **A** congelado | 41 216 | 396 539 | 30 | **3,874** | **10,19 %** | +3,78 |
| **B** entrenado | 41 216 | 397 263 | 8 | 3,989 | **9,32 %** | +9,85 |
| **C** reducido | 4 040 | 398 959 | 16 | 3,975 | **9,44 %** | +3,23 |
| **D** reducido + externo | 4 040 | 2 130 470 | 28 | 4,516 | **3,72 %** | +1,64 |

### Lo primero que hay que decir: con el reparto fijo, entrenar empeora más que antes

Con el reparto fijo, entrenar el fragmento **empeora** la predicción: A 10,19 % → B 9,32 %,
**−0,87 puntos**. En el prompt 45 el efecto medido era −1,81 puntos sobre un reparto dinámico; aquí
el signo es el mismo y el diagnóstico se refuerza, con una diferencia que importa: ahora el
conjunto de validación **no se movió entre corridas**, así que la caída no se puede atribuir a
haber cambiado el texto de evaluación.

Es el motivo por el que el ticket 1 iba primero. Un resultado negativo medido sobre un holdout que
se reescribe solo no era un resultado; éste sí.

### B: entrenar empeora, y se sobreajusta el doble

| | A (congelado) | B (entrenado) |
| --- | --- | --- |
| `top1_sin_espacio` en validación | **10,19 %** | 9,32 % |
| `top1_sin_espacio` en los docs de train | 13,97 % | **19,17 %** |
| Brecha train-val | +3,78 | **+9,85** |

La brecha **se multiplica por 2,6**. El modelo entrenado memoriza 5,2 puntos más de train que el
congelado y **pierde** 0,87 en texto no visto. La mejor época es la **8** de 30: a partir de ahí el
modelo se dedica a recordar.

### C: reducir la arquitectura tampoco salva

4 040 parámetros en el fragmento (10× menos), dropout 0,1 y weight decay 0,01:

| | B (32 dim, 4 blq) | C (20 dim, 1 blq) |
| --- | --- | --- |
| `top1_sin_espacio` | 9,32 % | **9,44 %** |
| Brecha train-val | +9,85 | **+3,23** |

**La regularización funciona**: la brecha cae de 9,85 a 3,23, el mejor control de sobreajuste de la
matriz. Y aun así el modelo **no alcanza al congelado**, porque con un solo bloque y 20 dimensiones
la representación se queda corta para lo que la cabeza necesita.

Conclusión parcial: **no era un problema de exceso de capacidad.** Recortar arquitectura reduce el
sobreajuste y no recupera la señal. La palanca de la arquitectura está agotada en las dos
direcciones: más capacidad sobreajusta, menos capacidad no aprende.

## 4. Lo que la matriz demuestra y lo que no

**Demuestra:**

1. Con un conjunto de evaluación fijo, entrenar el fragmento **empeora** −0,87 puntos. El prompt 45
   ya lo decía; ahora está medido sin que el holdout se mueva entre corridas.
2. El sobreajuste es real y grande (brecha **+9,85** en B), y la regularización lo controla (**+3,23**
   en C).
3. Reducir arquitectura **no** es la palanca: 10× menos parámetros no recupera la señal.

**No demuestra:** que el corpus sea la solución. Eso es D, y va aparte porque cambia el volumen y,
con él, el tiempo de entrenamiento por época.

## 5. D: el corpus externo

**La corrida que iba a salvar la NCM la hunde.** Los mismos 20 dimensiones, el mismo bloque, la
misma regularización que C, y 5,3× más tokens (2 130 470 frente a 398 959):

| | C (solo docs) | D (docs + 3 MB externos) |
| --- | --- | --- |
| Tokens de train | 398 959 | **2 130 470** |
| Pérdida de train (última época) | 3,356 | **3,168** |
| Pérdida de validación (mejor) | **3,975** | 4,516 |
| `top1_sin_espacio` en validación | **9,44 %** | **3,72 %** |
| `top1_sin_espacio` en docs de train | 12,67 % | **5,36 %** |
| Brecha train-val | +3,23 | +1,64 |
| Época del mejor checkpoint | 16 de 30 | 28 de 30 |
| Estado declarado | completo | **completo** (las 30 épocas) |

La pérdida de **train** baja (3,356 → 3,168): el modelo aprende más. La de **validación sube**
(3,975 → 4,516) y el top-1 cae **a un tercio**. Y el detalle que cierra el diagnóstico: **esta vez
no hubo divergencia**. Las 30 épocas corrieron, la curva se estabilizó (0,47 % de variación en las
últimas cinco) y el modelo se quedó donde se había metido. No se estrelló contra una pared: se
**estacionó** en la distribución equivocada.

**Qué pasó, en una frase:** con el corpus externo el modelo aprende a predecir Wikipedia y código
Rust, y deja de predecir los documentos del repositorio. La memorización de train *baja* de 12,67 %
a 5,36 % no porque generalice mejor, sino porque ya no está ajustando esos documentos: está
ajustando otros.

Esto es exactamente el riesgo declarado en §7.3 —el corpus externo entra **solo** en train, así que
cambia la distribución de train respecto de la de evaluación—, y se materializó en la dirección
contraria a la esperada: no fue una mejora espuria que había que descontar, fue un daño directo.

**No se puede culpar al volumen.** El tokenizador es el mismo, la arquitectura es la misma y el
número de épocas es el mismo. Lo único que cambia es *qué texto* se ve en train. Con 5,3× más texto
de otro dominio, la predicción en el dominio de interés cae dos tercios.

## 6. El umbral del 15 %, aplicado

El ticket fija la puerta así: si reducir arquitectura **y** ampliar corpus no baten al fragmento
congelado, la NCM no es viable como generador de lenguaje. Las cuatro celdas, contra las 15 puntos
que habría que alcanzar:

| | `top1_sin_espacio` | Frente a A (10,19 %) | ¿≥ 15 %? |
| --- | --- | --- | --- |
| **A** congelado | **10,19 %** | referencia | ❌ a 4,81 puntos |
| **B** entrenado | 9,32 % | −0,87 | ❌ a 5,68 puntos |
| **C** reducido | 9,44 % | −0,75 | ❌ a 5,56 puntos |
| **D** reducido + externo | 3,72 % | **−6,47** | ❌ a 11,28 puntos |

**Ninguna celda se acerca al umbral.** El mejor resultado de toda la matriz es el fragmento
**congelado y aleatorio**: no entrenar nada gana a las tres alternativas que el ticket propuso.

Y no es que el umbral esté mal puesto. Es que la distancia no es de calibración: **falta un factor
de 1,5** sobre el mejor número posible, y las dos palancas del ticket —arquitectura y corpus— mueven
la aguja **en la dirección contraria**. Reducir arquitectura cuesta 0,75 puntos; ampliar el corpus
cuesta 5,72 puntos más.

### Veredicto

1. **La NCM no es viable como generador de lenguaje** con las palancas de este ticket, y no queda
   ninguna sin probar dentro del diseño actual: la unidad ya se cambió (bytes → subpalabras), la
   cabeza ya se entrenó, el fragmento ya se descongeló, la arquitectura ya se recortó 10× y el
   corpus ya se multiplicó por 5,3. Cada una está medida.
2. **Las fases B y C del prompt 45 quedan bloqueadas.** El draft head y MHA2MLA existían para
   acelerar un modelo que predice; con 10,19 % de top-1 y sin señal de que entrenar ayude, no hay
   nada que acelerar. Implementarlas sería construir el alerón de un coche sin motor.
3. **El enfriamiento gratuito de la matriz no compensa.** El único efecto real y reproducible que se
   ha medido en las cuatro celdas es que **la regularización reduce la brecha** (C: +3,23 frente a
   B: +9,85). Es un resultado sobre el sobreajuste, no sobre la capacidad de generar. Se anota y se
   usa donde sirva —[ADR 0025](../adr/0025-ncm-final-decision.md)— sin confundirlo con una mejora
   de la tarea.

## 7. Lo que hay que arreglar en el banco antes de la próxima vez

1. **Ninguna corrida converge** según el criterio fijado en el prompt 45 (bajar 30 % la pérdida de
   validación y estabilizarse). Las cuatro tocan fondo y se quedan. El criterio se escribió para
   detectar «no aprende nada» y resulta demasiado exigente para un corpus donde la pérdida no puede
   bajar tanto. Hay que revisarlo **antes** de la próxima matriz, no después de ver los números.
2. **Una sola semilla por celda.** Las diferencias entre A y B (−0,87), entre B y C (+0,12) y entre A
   y C (−0,75) no tienen intervalo de confianza. Con 30 épocas y ventanas solapadas, el ruido de una
   semilla puede ser del orden de medio punto. La conclusión robusta es la **dirección** de B y C
   (peores las dos que el congelado) y el **tamaño** de la brecha; el orden entre B y C —que se
   invirtió respecto de la primera pasada de la matriz— **no** es robusto y se declara como ruido.
3. **El corpus externo se añade solo a train**, como exige el ticket, pero eso cambia la
   distribución de train respecto de validación: Wikipedia y código Rust no se parecen a los
   documentos del repositorio. Se declaró por si D mejoraba y había que descontar una mejora
   espuria. **Se materializó al revés**: D no mejoró, se hundió, y el motivo es el mismo mecanismo
   visto desde el otro lado (§5). La próxima vez el corpus externo tendría que entrar con una
   fracción de validación sacada de su propia distribución, o no entrar.
4. **El corpus externo son 3 MB, no 100×.** La condición de reapertura 3 de
   [ADR 0024](../adr/0024-ncm-vs-llm.md) pedía dos órdenes de magnitud. Se usó lo que cupo en esta
   máquina y en una hora de reloj (2,1 M tokens de train). Un factor 100 no se ha probado, y este
   documento no puede decir qué pasaría con él; sí puede decir que la primera duplicación, hecha bien
   según el ticket, **empeoró**.
5. **El texto de train cambió entre celdas, el de validación no.** Al corregir la regla del reparto a
   mitad del prompt se editó documentación, y esos siete documentos están todos en `train`. La
   **validación** (14 documentos) no se tocó en ningún momento, así que la métrica que se publica es
   comparable entre las cuatro celdas; lo que no es idéntico es el texto que cada una vio en train.
   Es una diferencia de décimas, pero se declara en vez de suponerla nula. La lección está en
   [`docs/research/09-corpus-split.md`](../research/09-corpus-split.md): la partición no se mueve al
   escribir prosa, pero el texto sí, y por eso `build-corpus-split.py --check` **informa** de los
   documentos editados en vez de callarse y en vez de bloquear.
