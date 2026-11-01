# La NCM como modelo de entropía: +22,2 % sobre el mejor compresor clásico

> **Este documento responde a una pregunta que el ADR 0027 dejó abierta a propósito.** Aquel cerró
> la NCM como **compresor standalone** (tokenizar + cuantizar + codificar) y concluyó que perdía
> contra zstd. Este mide otra cosa: si la **distribución del modelo** es un buen modelo de entropía
> para un codificador aritmético. Las dos respuestas conviven porque son dos preguntas distintas.
>
> Medido con `python scripts/measure-ncm-entropy.py`. Datos crudos en `examples/ncm-entropy.json`.
> **Fuera de muestra**: solo el split `test` de `examples/ncm-corpus-split.json`, 13 documentos que
> el modelo nunca vio durante el entrenamiento.

---

## El número

| Compresor | Bits/byte | Frente a la NCM |
| --- | --- | --- |
| **NCM + codificador aritmético** | **2,720** | — |
| bz2 nivel 9 | 3,496 | la NCM gana por **+22,2 %** |
| lzma preset 9e | 3,585 | +25,6 % |
| zlib nivel 9 | 3,605 | +26,1 % |

**La NCM gana en los 13 documentos, uno por uno.** No hay ninguno donde pierda.

## Roundtrip exacto

Los 13 documentos se codificaron y se descodificaron de vuelta; el flujo de tokens recuperado es
**idéntico** al original en los 13. El script falla con código 1 si algún roundtrip no coincide, así
que la cifra de compresión y la exactitud se verifican en la misma ejecución.

---

## Lo que esta cifra NO dice, dicho antes de que alguien lo pregunte

**1. El modelo pesa 2,78 MB y los documentos pesan 107 KB.**

La comparación es de **entropía por símbolo**, no de archivo autocontenido. Para archivar estos 13
documentos, el modelo ocupa 26 veces más que los datos. Esto sirve para un corpus grande o para un
nodo que ya tiene el modelo cargado —que es el caso de HECATE, donde la NCM es parte del organismo—
no para comprimir un fichero suelto y mandarlo.

**2. La NCM está entrenada en este dominio y los compresores clásicos no.**

Es un modelo de lenguaje entrenado con 140 documentos de este repositorio. bz2 y lzma no necesitan
entrenamiento. La comparación justa es «modelo entrenado contra compresor universal», y en ese marco
la NCM gana aquí porque el dominio coincide. En texto arbitrario el resultado no está medido y **no se
puede extrapolar**.

**3. Es lento.**

El codificador recorre la tabla acumulada por token y el codificador aritmético escribe bit a bit: del
orden de segundos por documento en Python puro. Sirve para medir y para archivar, no para un camino
caliente. Un codificador en Rust con tablas precalculadas sería dos órdenes de magnitud más rápido,
pero eso no está implementado y no se promete.

---

## Una medición que se descartó por contaminación

La primera versión de esta medición usó tres documentos de `docs/research/` y dio **2,683 bits/byte**
con un cálculo de entropía cruzada directo. Se descartó al comprobar el split. El conjunto de test
que produce la cifra vigente está congelado en `examples/ncm-test-manifest.txt` (16 rutas), y es el
que hay que usar para cualquier comparación futura:

| Documento | Split |
| --- | --- |
| `docs/research/00-repo-inventory.md` | **`train`** |
| `docs/research/01-ncm-vs-diffusion-vs-tokenization.md` | `validacion` |
| `docs/research/02-heterogeneous-expert-composition.md` | **`train`** |

Dos de los tres estaban en entrenamiento. La cifra era una medición **en entrenamiento** y no valía.
Se rehízo sobre `test`. La cifra válida es **2,720** y coincide con la contaminada dentro del 1 %, lo

> **Re-medida dos veces en el prompt 57, y la deriva es un problema estructural.** Añadir documentos
> a `docs/` puede meter alguno en el cubo `test` (el cubo depende de `sha256(ruta)`), y entonces el
> conjunto de prueba cambia y la cifra cambia con él:
>
> | Momento | Documentos en `test` | NCM | Ventaja sobre bz2 |
> | --- | ---: | ---: | ---: |
> | v3.8.0 (`04be4f7`) | 13 | 2,666 | +23,1 % |
> | tras `docs/adr/0035` | 14 | 2,678 | +22,9 % |
> | tras los documentos de cierre | 16 | **2,720** | **+22,2 %** |
>
> La conclusión no cambia (la NCM gana por más de 22 puntos en las tres mediciones) pero **la cifra
> publicada depende de cuánta documentación exista**, que es absurdo. No se arregla re-midiendo:
> se arregla **fijando el conjunto de prueba del NCM** en un manifiesto que no se mueva al añadir
> documentos —una lista de rutas congelada, no el cubo por hash— o midiendo siempre en una gate que
> recalcule. Es trabajo pendiente, y hasta que se haga, cualquier cifra del NCM debe citarse con
> **el número de documentos del conjunto de prueba al lado**.
que dice algo bueno del modelo —no memoriza— pero eso no justifica haber publicado la primera.

Este es el segundo caso de contaminación detectado en el proyecto, después del prompt 49. La lección
está escrita: **antes de medir con un modelo entrenado, mirar el split.**

---

## Dos codificadores que fallaron antes del bueno

El codificador que produce esta cifra es el **aritmético clásico con renormalización E1/E2/E3**. Antes
se intentaron dos y los dos fallaron con medición:

| Intento | Fallo | Cómo se detectó |
| --- | --- | --- |
| Rango-codificador de 32 bits con normalización por rango | `codigo - bajo` negativo al cruzar 32 bits | 3 de 12 tests fallaban |
| Variante *carryless* de Subbotin con 64 bits | Divergía en el símbolo 38 de 200 | El test de roundtrip de 200 símbolos |
| **Aritmético clásico E1/E2/E3** | — | **12 de 12 tests pasan** |

Los dos primeros están documentados en la cabecera de `python/hecate/ncm_entropy/arithmetic.py` con
el motivo, para que nadie los reintroduzca creyendo que es más simple.

---

## Qué implica para el organismo

1. **La distribución de la NCM es una señal de calidad real**, no un artefacto. Un modelo que
   comprime un 23 % mejor que bz2 fuera de muestra es un modelo que entiende el dominio.
2. **Esto habilita la pregunta del ticket 7**: si la distribución es buena, la **perplejidad** por
   tarea puede servir como señal de dificultad para el router —el cuello de botella que la v3.7.0
   dejó identificado.
3. **No reabre el ADR 0027.** Aquel medía el pipeline con su cuantización; éste mide la distribución.
   El ADR 0027 sigue siendo cierto para lo que dijo.

## Reproducir

```bash
python scripts/measure-ncm-entropy.py --json examples/ncm-entropy.json
python -m pytest tests/python/test_ncm_entropy_arithmetic.py -q
```
