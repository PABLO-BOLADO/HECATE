# La NCM de HECATE frente a la especificación: ¿puede generar lenguaje?

> **Rol:** auditoría cerrada. **No se escribe código de producción en este documento.** Se mide,
> se compara con la especificación de una NCM (VQ-VAE residual multiescala sobre unidades
> semánticas: subpalabras, codebooks por nivel con granularidad distinta, *nested dropout*) y se
> concluye si hay ruta técnica o no.
>
> **Fecha:** 2026-10-30, sobre `c803076`. Todas las cifras las produce
> `scripts/audit-ncm-unit.py`, y el informe completo de dos ejecuciones idénticas está en §9.
> Ninguna se cita de memoria ni se copia de otro documento.
>
> **Pregunta única:** ¿puede la NCM de HECATE recuperar ≥ 30 % de bytes en texto no visto, y qué
> haría falta exactamente?

---

## 0. Respuesta

**Con el diseño actual, no, y está medido.** El techo es del **5,67 %** en texto no visto con el
códec entrenado, y del **8,00 %** cuando se le da toda la capacidad que el diseño admite. Esos
números son **con los códigos perfectos**: ninguna cabeza puede superar a su propio códec, así que
son cotas superiores para cualquier trabajo futuro sobre la cabeza.

**Con subpalabras el techo del códec sube al 100 %, y eso no es un arreglo: es un cambio de
métrica.** La pérdida desaparece por construcción y «recuperación» pasa a significar «precisión de la
cabeza». La restricción se traslada a un sitio donde se puede medir, que es una mejora real y
distinta de la que el plan supone.

**Y por debajo hay un hallazgo que ninguna de las dos opciones arregla sola:** el objetivo actual es
un *fingerprint*. El **98,1 %** de las tramas de 16 bytes del corpus son distintas entre sí, y el
**98,96 %** de las de texto no visto no aparecieron al entrenar. No es un objetivo que el códec
reconstruya mal: es un objetivo que la cabeza **no puede haber aprendido**.

---

## 1. La tabla, pieza por pieza

| Pieza | Especificación de una NCM | Estado en HECATE | Qué falta |
| --- | --- | --- | --- |
| **Frontend de texto** | Unidades semánticas: subpalabras (BPE o similar) antes del VQ | **Byte crudo.** `text_to_frames` (`tokenizer_wrapper.py:294`) hace `(byte - 127.5) / 127.5` y mete 16 bytes por trama | Cambiar la unidad. Es la pieza que fija el techo (§3) y la que nadie ha tocado nunca |
| **Libro de códigos** | Residual multietapa, con **granularidad distinta por nivel** | Residual multietapa **correcto** (`decode_levels`, `:356`), pero `codebook_size` es **un solo escalar** (`:79`): las 3–4 etapas comparten tamaño | Tamaño por etapa. Es una desviación real, y de las tres que quedan es la **menos** importante (§4) |
| **Techo de códigos** | — | `codebook_size ** num_stages > 2**63` **se rechaza** (`:97`): `(2048, 6)` y superiores no arrancan | Límite de diseño explícito, no accidente. Cierra «más etapas» como palanca (§4) |
| **Cabezal de códigos** | Nivel a nivel, condicionado por el anterior | Existe y está duplicado: `NcmCodeHead` (`layer_fragment.py:628`, paralelo) y `NcmConditionedCodeHead` (`:834`, en cadena) | Nada estructural. La cabeza **nunca se ha entrenado contra texto**: existe y tiene tests de forma |
| ***Nested dropout*** | Sí, para que un prefijo parcial sea entrada válida | **Implementado** en `NcmConditionedCodeHead`: máscara por muestra (`_nested_mask`, `:1033`), probabilidad en `nested_dropout` (`:588`) | Nada, salvo que el valor por omisión es `0.0`: existe y está apagado |
| **Generación coarse-to-fine** | Reconstruir de grueso a fino, parando cuando baste | **Implementado** en las dos cabezas (`:703`, `:1147`) | Nada estructural |
| **Corpus** | El volumen que haga falta para que las unidades se repitan | ~700 KB de markdown de `docs/` | Más texto, y sobre todo **unidades que se repitan** (§3.3) |

Tres desviaciones de la especificación, y sólo una duele. La intuición razonable sería culpar a la
granularidad de los libros; la medición dice que la granularidad es la de menos.

---

## 2. Cómo se mide

Corpus: `docs/**/*.md`, partido 70/30 en bytes → **703 670 B de entrenamiento** y **128 000 B de no
visto**. Se entrenan **sólo los libros de códigos** (`NcmTokenizer.train_codebooks`, `:444`); la
cabeza y el transformer no se tocan. Es deliberado: lo que se mide así es el **techo del códec**, que
es independiente de la cabeza y por tanto una cota superior para cualquier cabeza futura.

La métrica es la del proyecto: coincidencia **byte a byte, posición a posición**. Contar subcadenas
inflaría la cifra en textos repetitivos, y por eso no se cuenta.

**Una trampa de instrumento que costó una ronda**: `VectorQuantizer.update` **re-siembra los códigos
muertos hacia muestras del lote en cada llamada**, con una intensidad de `commitment`. Entrenar por
trozos de 256 tramas multiplica esos reinicios por 8 respecto a una sola llamada y **destruye la
convergencia**: medido, «mismo texto» daba **6,69 %** troceado frente a **93,95 %** en una sola
llamada. El troceo sí es correcto para codificar, porque `encode_frames` no tiene estado. Queda
escrito en `entrenar()` del script para que no se repita.

---

## 3. Lo que se midió, y por qué decide

### 3.1 El códec memoriza y no generaliza

`K=2048`, 4 etapas, 2 000 tramas de entrenamiento, 20 epochs:

| | Recuperación |
| --- | --- |
| Entrenado y evaluado sobre el **mismo** texto | **93,95 %** |
| Entrenado y evaluado sobre texto **no visto** | **5,67 %** |

El error mediano en no visto es **5** y el **43,3 %** de los bytes caen a **4 unidades o menos** del
original. El códec puede representar texto casi perfectamente; lo que no puede es representar texto
que no ha visto. Es coherente con el control negativo del T1: con los códigos barajados al azar la
recuperación cae al 0,59 %, así que el 5,67 % no es ruido — es información real mal cuantizada.

### 3.2 El error es de vecindad de ASCII, cuantificado

Pares (original → reconstruido) más frecuentes en texto no visto:

| Original | Reconstruido | Δ | Veces |
| --- | --- | --- | --- |
| `' '` (32) | `'!'` (33) | +1 | 1 090 |
| `' '` | `'?'` (31) | −1 | 1 039 |
| `' '` | `'"'` (34) | +2 | 1 022 |
| `' '` | `'#'` (35) | +3 | 909 |
| `' '` | `'*'` (30) | −2 | 902 |
| `' '` | `'$'` (36) | +4 | 796 |
| `' '` | `')'` (29) | −3 | 734 |
| `' '` | `'%'` (37) | +5 | 727 |

El `|Δ|` medio de **todos** los errores es **9,68** (mediana 7). Si la confusión fuera aleatoria
sería **~85**. La hipótesis que el T1 del prompt 41 dejó escrita —«un VQ sobre bytes modela vecindad
numérica: confunde `e` con `f`, no `e` con `q`»— **queda confirmada y cuantificada**, no aceptada por
autoridad. El espacio (32) es el primer damnificado porque es el carácter más frecuente y su
vecindario en ASCII es la puntuación.

### 3.3 El dato que cierra el caso: el objetivo es un *fingerprint*

| | Trama de 16 bytes (diseño actual) | Subpalabra, vocab 2048 |
| --- | --- | --- |
| Unidades distintas en el **corpus completo** de entrenamiento | 43 163 de 43 980 (**98,1 %**) | 1 898 en uso |
| Frecuencia **mediana** del objetivo (sobre 4 000 tramas) | **1** | **43** |
| Objetivos distintos en esas 4 000 tramas | 3 960 de 4 000 | 1 898 en uso |
| Bytes por unidad | 16 | **3,23** |
| **Objetivo de holdout ya visto al entrenar** | **1,04 %** | **100,00 %** |

Con `frame_dim=16`, el **98,1 %** de las tramas del corpus son distintas entre sí: cada una es un
patrón único de 16 bytes. Al entrenar con 4 000 tramas y pedirle al códec que codifique texto no
visto, **sólo el 1,04 %** de las tramas resultantes tienen un tuplo de códigos que ya apareció. Ese
1,04 % es el **techo de cualquier clasificador** que prediga el tuplo exacto — cabeza incluida.

Con subpalabras (BPE por bytes, 2 048): **1 898** unidades en uso, frecuencia mediana **43**, y el
**100 %** de los tokens del holdout tienen un id que ya estaba en el vocabulario (BPE por bytes no
produce `UNK`). Eso no es un objetivo que ya se acierte; es un objetivo **que se puede aprender**.

---

## 4. Más capacidad no arregla esto

Si el problema fuera «el libro es pequeño», subir el libro lo resolvería. Barrido del techo de
holdout, 4 000 tramas de entrenamiento, 10 epochs, mismas tramas para todas las filas:

| K | Etapas | Bits por trama | Recuperación |
| --- | --- | --- | --- |
| 32 | 3 | 15 | 1,88 % |
| 128 | 3 | 21 | 2,51 % |
| 512 | 4 | 36 | 4,52 % |
| 2 048 | 4 | 44 | 6,95 % |
| 4 096 | 4 | 48 | 8,00 % |

Crece, pero **desacelera**: duplicar el libro de 2 048 a 4 096 compra **1,05 puntos**. Y no hay dónde
seguir: `(2048, 6)` y `(4096, 6)` los rechaza la propia validación (`tokenizer_wrapper.py:97`) porque
el espacio de códigos se topa con 2⁶³.

Como indicio de que el número **no es intrínseco del diseño sino del presupuesto**, en una pasada
aparte con **8 000** tramas y 15 epochs la fila de 2 048/4 dio **8,06 %** en vez de 6,95 %. El techo
depende del volumen de texto al menos tanto como de la capacidad del libro. Eso no se ha barrido aquí
con presupuesto constante, y por eso aparece en §8 como medición pendiente, no como conclusión.

---

## 5. Qué hacen las subpalabras, y qué no

Esta es la parte donde el plan de cuatro pasos necesita una corrección, porque junta dos problemas
distintos.

**Lo que sí hacen.** Eliminan la imposibilidad de §3.3: el objetivo deja de ser un *fingerprint* de 44
bits y pasa a ser una clasificación de 2 048 clases cuya frecuencia mediana es 43. Ningún arreglo
posterior a la cabeza sirve mientras el objetivo tenga ese techo.

**Lo que no hacen.** No suben la «recuperación de bytes» **del códec**, porque con subpalabras el
códec deja de tener pérdida: `decode(código)` es una búsqueda en tabla que devuelve la cadena del
token. La recuperación pasa a ser exactamente

$$\text{recuperación} = P(\text{token acertado}) \times \text{cobertura}$$

y la cobertura es 1,0 (no hay `UNK`). **Así que la recuperación pasa a ser la precisión top-1 de la
cabeza, y nada más.**

Consecuencia: el paso 3 del plan —«medir la recuperación; si pasa de 30 %, ya tiene sentido entrenar
la cabeza»— **tiene un error de orden**. Después de las subpalabras, la recuperación *es* la cabeza:
no se puede medir antes de entrenarla, y no hay umbral del códec que desbloquee nada, porque el códec
ya no pierde. Lo que hay que conservar es otra comprobación, barata: **que el códec token-alineado
recupere el 100 %** cuando se le dan los códigos verdaderos. Eso es un guardián, no una meta.

**Y una tercera vía que conviene descartar en voz alta.** Bajar `frame_dim` a 1 haría el objetivo un
solo byte entre 256, con frecuencias altísimas: sería *muy* predecible. Pero cada código
transportaría 8 bits y no habría compresión alguna, así que la NCM dejaría de comprimir. La regla que
sale de §3.3 y §4 no es «subpalabras», es más general: **la unidad tiene que repetirse lo suficiente
para ser aprendible y ser lo bastante grande para comprimir.** Subpalabras a 3,23 bytes/token es el
único punto del eje medido que cumple las dos; `frame_dim=16` cumple sólo la segunda y `frame_dim=1`
sólo la primera.

---

## 6. Veredicto

**¿Puede el diseño actual llegar al 30 % de bytes en texto no visto? No, y la razón está medida.**

1. Con los códigos **perfectos**, el techo de holdout es del **5,67 %** (§3.1) y sube como mucho al
   **8,00 %** añadiendo toda la capacidad que el diseño admite (§4), con un máximo estructural en 2⁶³.
2. La causa no es la cabeza ni el transformador: es el **códec**, que aproxima un valor numérico
   donde la métrica exige exactitud. Se equivoca de vecino de ASCII, con `|Δ|` medio 9,68 (§3.2).
3. Y por debajo hay algo peor: **el objetivo no se repite** (§3.3). Aunque el códec fuera perfecto,
   el 98,96 % de las tramas de holdout tendrían un tuplo que la cabeza nunca podría haber aprendido.

**¿Hay ruta técnica concreta al 30 %? Sí, una, y es la que el plan apunta: cambiar la unidad de
cuantización a subpalabras.** Pero hay que decir con precisión qué desbloquea y qué no:

- **Desbloquea** que el objetivo sea aprendible (1,04 % → 100 % de objetivo conocido) y que la
  pérdida del códec deje de existir.
- **No desbloquea** el 30 % por sí sola. El 30 % pasa a ser una afirmación sobre la **precisión top-1
  de la cabeza** en una clasificación de 2 048 clases, y eso no se ha medido nunca porque la cabeza
  nunca se ha entrenado contra texto.
- **Para calibrar la expectativa**: la clase más frecuente ronda el 3–4 % del tráfico y hacen falta
  1 029 tokens para cubrir el 90 %. Un modelo que sólo mirase frecuencias devolvería un dígito bajo.
  Llegar al 30 % exige que la cabeza use la información de las activaciones, no la frecuencia. Es
  exigente, es plausible, y **hoy es una hipótesis falsable, no un resultado**.

**Lo que este diagnóstico NO autoriza a decir.** No autoriza a afirmar que «subpalabras + codebook por
nivel llega al 30 %». Llega a que el 30 % sea *posible*; que se alcance depende de la cabeza y del
corpus. Y de las tres desviaciones de §1, la granularidad por nivel es la que menos importa: con la
capacidad en saturación (§4), repartir los mismos bits entre etapas distintas es optimización de
segundo orden.

---

## 7. Lo que no es el problema (para no gastar ahí)

- **El harness adaptativo.** Trunca profundidad y reconstruye menos etapas. Está por encima de un
  modelo que no genera lenguaje; ninguna política arregla el códec. Documentado en
  `docs/architecture/ncm-harness.md` §6.
- **La cabeza.** No está mal: **no está entrenada**. Confundir «no hay resultado» con «el diseño de
  la cabeza es incorrecto» llevaría a reescribir la única pieza que no hay que tocar.
- **El *nested dropout*.** Está implementado y con tests, por muestra. Su valor por omisión es `0.0`:
  una decisión de configuración, no una carencia.
- **Más epochs.** El entrenamiento prolongado sobre el mismo texto sube la cifra de entrenamiento
  (memorización) y no la de holdout. El T1 ya lo midió: 95,03 % a 20 epochs sobre el mismo texto,
  9,65 % en holdout.

---

## 8. Qué habría que medir después, y en qué orden

Cada paso con su criterio de falsación, para que ninguno se dé por bueno sin número:

| # | Medición | Criterio |
| --- | --- | --- |
| 1 | Sustituir la unidad por subpalabras y comprobar que el códec token-alineado recupera el **100 %** con códigos verdaderos | Guardián, no meta. Si no da 100 %, el códec nuevo tiene un fallo propio |
| 2 | Precisión **top-1 de la cabeza** sobre holdout, con la cabeza entrenada | El número que sustituye al 9,65 %. Es el único que decide |
| 3 | Curva precisión vs. **volumen de entrenamiento** (§4 no la barrió con presupuesto constante) | Si satura antes del 30 %, no es cuestión de datos y hay que revisar la cabeza. Si sigue subiendo, es cuestión de corpus |
| 4 | Sólo si el paso 2 llega al 30 %: calidad de texto y A/B de políticas (T5 del prompt 42) | Con menos del 30 %, el juez de texto puntúa ~0 con cualquier política y la tabla A/B son dos ceros |

**Sobre el ADR 0024 (NCM vs LLM).** Este diagnóstico cambia su punto de partida: la comparación
honesta no es «NCM al 9,65 % contra un LLM», porque ese 9,65 % es el techo de un códec que nunca se
diseñó para generalizar, no el de una NCM. El ADR debe escribirse **después** del paso 2, con la
precisión de la cabeza delante. Escribirlo antes sería documentar el veredicto de una comparación que
todavía no tiene los dos lados.

---

## 9. Reproducir

```bash
.venv/Scripts/python.exe scripts/audit-ncm-unit.py
```

Cinco secciones: el objetivo con subpalabras, unicidad de las tramas, el contraste
memorizar/generalizar con la estructura del error, el barrido de capacidad y la novedad del objetivo.
Tarda unos minutos en CPU y no toca pesos del transformer.

Informe de dos ejecuciones consecutivas en esta máquina, idénticas entre sí:

```
train 703,670 B · holdout 128,000 B

1. El objetivo con unidades de subpalabra
    vocab  bytes/token  freq mediana  holdout visto %
     1024         2.67         118.0          100.00 %
   902 tokens en uso, 497 cubren el 90 % del trafico, 6 vistos una sola vez
     2048         3.23          43.0          100.00 %
   1,898 tokens en uso, 1,029 cubren el 90 % del trafico, 16 vistos una sola vez

2. ¿Se repite el objetivo?
   frame_dim= 8: 87,959 tramas, 68,538 distintas ( 77.9 % unicas)
   frame_dim=16: 43,980 tramas, 43,163 distintas ( 98.1 % unicas)

3. ¿Memoriza o generaliza? (K=2048, 4 etapas)
   mismo texto:  93.95 %
   no visto:      5.67 %
   error mediano=5.0 medio=8.10 a<=4=43.3 %
   |delta| medio=9.68  mediana=7  (al azar seria ~85)

4. Techo del codec con 4,000 tramas de entrenamiento
        K  etapas  bits  recuperacion %
       32       3    15           1.88 %
      128       3    21           2.51 %
      512       4    36           4.52 %
     2048       4    44           6.95 %
     4096       4    48           8.00 %

5. Novedad del objetivo: ¿la cabeza podria haberlo visto antes? (K=2048, 4)
   tuplos distintos en train: 3,960 de 4,000
   frecuencia por tuplo: mediana=1.0 media=1.01 max=4
   tuplos vistos una sola vez: 3,926
   holdout: 8,000 tramas, 83 con tuplo ya visto (1.04 %)
```

**Trampa de esta máquina.** El intérprete se cae con *segmentation fault* (código 139) de forma
intermitente en este script, a veces en la sección de Python puro. No es lógica: la misma orden ha
completado con `EXIT=0` en dos ejecuciones consecutivas y las dos salidas eran iguales (`diff`). Si
cae, volver a lanzarlo; si se repite, bajar `MAX_PALABRAS` en el script. Es el mismo tipo de fallo
que ya obligó a acotar el vocabulario del BPE.
