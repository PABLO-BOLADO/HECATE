# Auditoría del techo de recuperación de la NCM

> Qué recupera de verdad el cuantizador NCM, medido con el libro de códigos **entrenado** y
> evaluado sobre **texto que no ha visto**. Cierra la pregunta que `docs/ncm.md` §5.bis dejó
> abierta y **corrige la cifra que allí se publica**.

Instrumento: [`scripts/audit-ncm-recovery.py`](../../scripts/audit-ncm-recovery.py).
Medido el 2026-10-30 sobre este árbol, CPU, `torch 2.15.0+cpu`.

---

## 1. El hallazgo que hay que leer primero

`docs/ncm.md` §5.bis publica esta tabla, bajo el título «Códigos exactos —es decir, con una
cabeza perfecta y sin error de predicción—»:

| `codebook_size` | `num_stages` | Publicado | **Medido hoy, libro al azar** | **Medido hoy, libro entrenado (train)** |
| --- | --- | --- | --- | --- |
| 32 (omisión) | 3 | 0,83 % | 0,64 % | 2,31 % (20 ép.) |
| 128 | 3 | 3,96 % | 0,84 % | 3,99 % (20 ép.) |
| 512 | 4 | 13,3 % | 0,80 % | 23,17 % (20 ép.) |
| 2 048 | 4 | **25,8 %** | **0,78 %** | **25,54 % (60 ép.)** |

**La columna publicada no es la del libro al azar: es la del libro entrenado, y no lo dice.**

La prueba está en la última columna: con `K = 2 048` y 4 etapas, entrenando el libro sobre el
mismo texto, la recuperación es **25,54 %**, que reproduce el 25,8 % publicado hasta la primera
cifra decimal. Sin entrenar, la misma configuración da **0,78 %**.

Y el salto no es gradual: es una fase de transición.

| Épocas | Recuperación exacta | ±1 unidad |
| --- | --- | --- |
| 0 | 0,78 % | 2,50 % |
| 5 | 3,25 % | 9,61 % |
| 10 | 13,14 % | 37,68 % |
| **20** | **95,03 %** | 99,67 % |
| 40 | 97,93 % | 99,69 % |

Ese 95 % con 20 épocas es **memorización**, no cuantización: el libro ha aprendido los
centroides de las 2 010 tramas concretas de `README.md`. Codificar el mismo texto que se usó
para entrenar mide la memoria del libro, no su capacidad de representar texto nuevo.

---

## 2. La medida honesta: entrenar en `docs/`, evaluar en texto no visto

El libro se entrena **solo** con `docs/` (203 564 bytes de otros ficheros) y se evalúa sobre
`README.md` (32 434 bytes, que nunca ha visto) y sobre un tramo reservado de `docs/`
(40 610 bytes, fuera de la ventana de entrenamiento). Resultado con 60 épocas:

| `K` | etapas | train | test `README.md` | test `docs` reservado |
| --- | --- | --- | --- | --- |
| 32 | 3 | 3,20 % | 3,08 % | 3,02 % |
| 128 | 3 | 3,81 % | 3,46 % | 3,64 % |
| 512 | 4 | 7,75 % | 6,22 % | 6,22 % |
| **2 048** | **4** | 25,54 % | **9,59 %** | **9,65 %** |

**La cifra honesta es 9,6 %, no 25,8 %.** El cuantizador generaliza —9,6 % sobre texto no
visto es 12× el azar— pero **el techo real está a un tercio de lo publicado**.

Nótese la brecha entre train (25,54 %) y test (9,59 %) con `K = 2 048`: es sobreajuste del
libro de códigos. Con `K = 32` la brecha desaparece (3,20 % frente a 3,08 %) porque hay tan
pocos centroides que no puede memorizar nada. El compromiso entre las dos columnas es el que
decide el tamaño del libro, no la columna de train.

---

## 3. El defecto de método, y por qué importa

`docs/ncm.md` afirma que «la constante `TEXT_RECOVERY_AT_DEFAULTS` guarda el 0,83 % y
`tests/python/test_ncm_decode.py` falla si alguien cambia la capacidad sin actualizarla, de modo
que la cifra no pueda quedarse mintiendo». **La constante protege la cifra del libro al azar, no
la del libro entrenado**, y la tabla de arriba publica la segunda sin decir que lo es.

Consecuencia práctica: el proyecto llevaba dos releases concluyendo que «el techo es de
capacidad, no de diseño» a partir de una cifra que **describía el estado de un libro de códigos
que nadie entrena**. La conclusión cualitativa sobrevive (más libro = más recuperación), pero el
número que la sostenía era el de train.

Y hay un segundo defecto: **`NcmTokenizer.train_codebooks()` existe y no lo llama nadie en
producción.**

```
$ git grep -n "\.update(" -- python
python/hecate/ncm_tokenizer/tokenizer_wrapper.py:478:   stage.update(residual, rate, ...)
```

`train_codebooks` → `stage.update` es el único camino, y sus únicos llamadores están dentro del
propio módulo (`train_text`) y en `tests/python/test_tokenizer.py:142`, que entrena un
cuantizador suelto con datos aleatorios para comprobar que no revienta. **El libro de códigos
que sirve producción se inicializa al azar y se queda así.**

---

## 4. ¿Es alcanzable el 30 % que pedía el ticket?

**No, con este cuantizador.** El máximo global medido, con el libro entrenado y sobre texto no
visto, es **9,65 %**. Para llegar al 30 % habría que multiplicar por tres, y el barrido muestra
que la curva se aplana: de `K = 512` a `K = 2 048` (4× el libro) la recuperación sube de 6,22 %
a 9,59 %, no un 4×.

Según el criterio de salida del ticket, eso **cambia la naturaleza del trabajo**:

> «Si el techo < 30 %, el Ticket 2 cambia de naturaleza: de entrenar cabezas a rediseñar el
> cuantizador.»

### Por qué el techo es estructural, no de capacidad

El frontend de texto convierte cada byte en **una componente de la trama**:

```python
frames.append([(byte - 127.5) / 127.5 for byte in padded])
```

Con `frame_dim = 16`, cada trama son 16 bytes, y cada trama se codifica con `num_stages`
índices. Para acertar un byte hace falta que el centroide reconstruido caiga a **menos de 0,5
unidades** del valor original, es decir, que acierte el byte exacto — y con 4 etapas de 2 048
centroides el error residual medido es 0,001, que *sí* está por debajo de 0,5 en media. El
límite no es la precisión media: es que **un VQ sobre bytes no modela estructura lingüística**,
modela vecindad numérica. Los bytes `e` y `f` están a distancia 1 y los confunde; los bytes `e`
y `q` no. Un cuantizador que no sabe que ambas son letras frecuentes en español no puede
priorizar cuál equivocar.

Para pasar del 9,6 % hace falta cambiar **qué** se cuantiza, no **cuántos** centroides hay. Las
tres vías, en orden de coste:

1. **Cuantizar subpalabras, no bytes.** Un tokenizador BPE con 8 000–32 000 tokens tiene un
   vocabulario con el que un VQ sí puede trabajar, porque los símbolos son frecuentes por
   construcción. Es el diseño de cualquier NCM con vocabulario.
2. **Cuantización residual con más etapas y libros grandes.** Sube la curva pero no la rompe:
   4 etapas ya dan 9,6 %; 8 etapas sobre bytes probablemente lleguen al 20 % pagando un coste
   de decodificación que hace la NCM más lenta que un LLM pequeño.
3. **Predecir bytes con contexto** (una cabeza autorregresiva) en lugar de cuantizar bytes
   independientes. Es lo que hace un LLM, y es lo que el proyecto decía no querer.

---

## 5. Lo que este documento sí afirma y lo que no

**Afirma:**

- La cifra de 25,8 % publicada en `docs/ncm.md` §5.bis **no se reproduce con el libro al azar**;
  se reproduce con el libro entrenado sobre el mismo texto (25,54 %), y el documento no lo dice.
- Entrenar el libro de códigos multiplica la recuperación por ~17 sobre el mismo corpus
  (0,78 % → 13,14 % con 10 épocas) y hasta 122× con 20 épocas (0,78 % → 95,03 %), pero eso último
  es memorización.
- Sobre **texto no visto**, el techo honesto es **9,65 %** con `K = 2 048`, 4 etapas y 60 épocas.
- `NcmTokenizer.train_codebooks()` **no lo llama nadie en producción**: el libro que usa el
  servicio está al azar.

**No afirma:**

- Que la NCM sea imposible. Dice que un VQ sobre bytes independientes no llega al 30 %, y que
  para llegar hace falta cambiar la unidad que se cuantiza (subpalabras), no el tamaño del libro.
- Que entrenar la cabeza de códigos sea inútil: sigue siendo necesario para llegar a texto desde
  activaciones. Dice que **no es el cuello de botella**, y que entrenar la cabeza primero habría
  sido optimizar el eslabón que no era el límite.

---

## 6. Reproducirlo

```bash
# Barrido completo: 6 configuraciones x 2 corpus, libro al azar y entrenado
python scripts/audit-ncm-recovery.py --epochs 10

# La medida honesta: train en docs/, test en texto no visto
python scripts/audit-ncm-recovery.py --holdout 60

# En JSON, para graficar
python scripts/audit-ncm-recovery.py --holdout 60 --json holdout.json
```

El script no entrena ninguna cabeza ni toca pesos del transformer: solo el libro de códigos.
Tarda ~2 min con 10 épocas y ~4 min con 60.
