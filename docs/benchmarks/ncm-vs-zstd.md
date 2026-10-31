# La NCM como compresor, medida contra zstd y gzip

> Ticket 12 del prompt 47. Instrumento: `scripts/measure-ncm-vs-zstd.py`.
> Datos crudos: [`examples/ncm-vs-zstd.json`](../../examples/ncm-vs-zstd.json).
>
> El ADR 0025 decidió que la NCM **no genera lenguaje y sí comprime bytes**. Ese ADR midió lo primero.
> Esto mide lo segundo: **cuánto comprime la NCM frente a un compresor de propósito general**, que es
> la única pregunta que decide si el compresor tiene sentido en el producto.
>
> **La REGLA DE PRIORIDAD del prompt 47 se respeta**: este documento **no cambia el diseño de la NCM**.
> Mide y publica.

## 1. Cómo se mide, y por qué así

* **Los mismos diez documentos para los tres compresores.** Se fijan por orden alfabético de
  `docs/**/*.md`, no por muestreo: un muestreo elegido después de ver los resultados sería elegir el
  corpus que conviene.
* **Sin fuga de datos.** El tokenizador de subpalabras **se entrena** con 125 documentos y se mide con
  los 10 que **no** participaron. Entrenarlo con el texto que luego comprime daría un ratio mejor del
  que será en producción.
* **El códec es el de la NCM, no una aproximación.** `SubwordTokenizer` con vocabulario 4096 —el mismo
  de `data/ncm-tokenizer-v2/subword.json`— y los identificadores empaquetados a **12 bits**, que es lo
  que cabe en 4096 entradas. Guardar un `uint16` por identificador habría sido más cómodo y habría
  medido 16 bits, que no es el vocabulario que hay.
* **La pérdida se comprueba, no se supone.** `decode(encode(x)) == x` byte a byte para los 10
  documentos. El tokenizador emite byte a byte lo que no está fusionado y nunca produce un token
  desconocido, así que la pérdida es cero **por construcción y por medida**.

## 2. El resultado

| compresor | original | comprimido | ratio | compresión | descompresión | pérdida |
| --- | --- | --- | --- | --- | --- | --- |
| **NCM subpalabras 12 bits** | 84 429 B | 56 741 B | **1,488** | 154,2 ms | 103,5 ms | 0 B |
| **zstd -19** | 84 429 B | 36 322 B | **2,324** | 12,6 ms | 0,2 ms | 0 B |
| **gzip -9** | 84 429 B | 37 177 B | **2,271** | 1,8 ms | 0,3 ms | 0 B |

Bytes por token del códec: **1,49** (84 429 bytes / 56 741 identificadores de 12 bits).

### Lo que dicen estas cifras

1. **La NCM comprime un 36 % menos que zstd -19** sobre el mismo texto. No es un empate: son 20 419
   bytes más en 84 KB.
2. **`gzip -9` comprime casi igual que `zstd -19` y en 1,8 ms.** Es decir: gzip, que está en la
   biblioteca estándar de cualquier lenguaje desde 1992, bate a la NCM en ratio **y** en tiempo, y no
   necesita un vocabulario entrenado.
3. **La NCM es 12 veces más lenta comprimiendo y 500 veces más lenta descomprimiendo.** La
   descompresión de gzip son 0,3 ms frente a 103,5 ms de la NCM, y la descompresión es el camino
   caliente: es lo que se hace cada vez que se lee un dato.

## 3. Por qué pierde, y no es un fallo de implementación

Un BPE sobre bytes con vocabulario 4096 llega a **1,49 bytes por token**. Eso significa que cada
identificador de 12 bits sustituye a 1,49 bytes: **12 bits para codificar 11,9 bits de información**.
El códec apenas comprime porque su unidad es demasiado pequeña.

`zstd` y `gzip` no tienen ese problema porque **no codifican símbolos**: encuentran repeticiones
largas —una frase, un bloque de tabla markdown, un enlace— y las sustituyen por referencias a
distancias. Un compresor de diccionario explota la redundancia de secuencias; un tokenizador explota
la frecuencia de pares de bytes. Sobre texto en español con mucha estructura repetida, la segunda
gana por goleada.

**La NCM está haciendo bien lo que hace.** El problema es que lo que hace no es lo que hace falta para
comprimir.

## 4. La lectura correcta del ADR 0025

El ADR 0025 dijo «la NCM es un compresor de bytes, no un generador». Estas cifras **no reabren** esa
decisión: la confirman y la empeoran en un eje que no se había medido. La NCM no es un compresor
competitivo. Es un códec de vocabulario entrenado que, sobre texto de documentación, queda por detrás
de `gzip` en las dos dimensiones que importan.

Lo que el ADR sí dijo con precisión y este experimento no toca: **la NCM no genera lenguaje**. Ese
resultado sigue en pie y era el que decidía si el producto era un generador o un orquestador.

## 5. Lo que estos números no dicen

1. **No se midió la NCM sobre lo que la NCM estaba pensada.** Su corpus de entrenamiento es
   documentación de este repositorio, y su unidad son subpalabras de ~1,5 bytes. Sobre un dominio con
   vocabulario muy repetitivo y corto —logs de un servicio, por ejemplo— la ventaja podría cambiar de
   signo, porque el vocabulario entrenado se ajustaría mucho más. No se midió y no se afirma.
2. **No se midió con diccionario entrenado en `zstd`.** `zstd --train` con un diccionario del mismo
   dominio habría mejorado todavía más al clásico, así que la comparación **favorece** a la NCM, no lo
   contrario.
3. **No se midió el coste del vocabulario.** El artefacto de 4096 entradas ocupa 175 852 bytes y hay
   que enviarlo una vez; para 84 429 bytes de texto el vocabulario pesa **el doble que el texto**. En
   un cálculo de extremo a extremo la NCM perdería más todavía.
4. **Tres compresores y diez documentos.** Es suficiente para ver una diferencia del 36 %, y no
   suficiente para estimar el comportamiento sobre otros dominios.

## 6. Estado del ticket

**Completado como medida.** El bloqueador que tenía —ni `zstd` ni `zstandard` instalados— se resolvió
instalando `zstandard` en el entorno de desarrollo como herramienta de medida, igual que se hizo con
`pyarrow` en el prompt 46. No es una dependencia del producto: `pyproject.toml` no la declara.

Y no se ha tocado **nada** del códec: ni el vocabulario, ni el número de merges, ni la unidad de
cuantización. Es la regla de prioridad del prompt, y aquí es además la lectura honesta: el resultado
dice que la NCM pierde como compresor, y cambiar el diseño para que gane sería responder a una medida
con otra medida.
