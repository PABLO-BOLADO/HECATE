# Comprimir el contexto para que quepa en la célula que lo recibe

> Ticket 5 del prompt 47. Instrumento: `scripts/measure-context-compression.py`.
> Implementación: `python/hecate/runtime/context_compressor.py` (27 tests).
> Datos crudos: [`examples/context-compression.json`](../../examples/context-compression.json).
>
> En un tejido, una célula no recibe sólo la pregunta: recibe el contexto que otra acumuló. Este
> repositorio tiene **128 documentos y 102 671 términos** de documentación. Una célula de 0,5 B tiene
> una ventana corta. **El coste del tejido crece con el contexto, y sin compresión crece más rápido
> que la capacidad de las células que lo componen.**
>
> **Resultado: el 90 % del contexto se puede tirar sin pérdida medible**, con una consulta normal
> (100 % de recall con el 10 %) o parafraseada (también 100 % al 10 %). El azar necesita el contexto
> entero para llegar al mismo sitio.

## 1. Las tres premisas del ticket que no se sostienen

El ticket pedía una capa lineal entrenada al 1 % de un LLM objetivo, 500 pares del banco de calidad e
integración con `ExpertRouter`. Las tres son falsas en este repositorio, y se demuestran con
`git grep` y con una medición **antes** de escribir el código:

### 1.1 El banco no tiene 500 pares, ni tiene contexto

```text
tareas declaradas: 100          # git grep "pub const TAREAS"
palabras por referencia: min=1 mediana=1 max=7
referencias de 1 palabra: 59 de 100
```

Comprimir una referencia de **un token** no es un problema: es una división por cero. El banco de
calidad sirve para medir respuestas, no para entrenar un compresor de contexto. El contexto que sí
existe y sí pesa son los 128 documentos de `docs/`.

### 1.2 No hay LLM objetivo sobre el que entrenar una capa

```text
$ ls /c/hecate-engines/models/
qwen2.5-0.5b-instruct-q4_k_m.gguf
qwen2.5-coder-0.5b-instruct-q4_k_m.gguf
SmolLM2-360M-Instruct-Q4_K_M.gguf

$ python -c "import transformers"
ModuleNotFoundError: No module named 'transformers'
```

Los tres modelos están en **GGUF cuantizado Q4_K_M**, que no es diferenciable. ComprExIT necesita los
embeddings de entrada del modelo para concatenar sus *soft tokens*, y con `llama-server` por HTTP no
se pueden inyectar tensores. Ni se puede entrenar ni se puede inferir con `soft tokens`.

### 1.3 `ExpertRouter` es Rust, no Python

```text
crates/core/mesh-router/src/expert_router.rs:296:pub trait ExpertRouter: Send + Sync {
```

Es un trait del plano de control. El plano de datos habla gRPC con él y esa frontera no transporta un
compresor. «Integrarlo con `ExpertRouter`» exigiría un cambio de protocolo, que es otro ticket.

## 2. La corrección: qué se conserva de ComprExIT y qué no

**Se conserva** lo que hace útil a ComprExIT: el corazón es una **proyección lineal aprendida** de
`vocabulario x dimensiones` —356 160 parámetros, el **0,10 %** de un modelo de 0,5 B en Q4— y se
**entrena por descenso de gradiente**, no por descomposición espectral, con una pérdida contrastiva
que acerca los pasajes del mismo documento y aleja los demás.

**No se conserva** el mecanismo: aquí la proyección **selecciona pasajes** en vez de sustituirlos por
*soft tokens*, porque sin pesos del LLM objetivo no hay dónde enchufarlos. Por eso el módulo no se
llama ComprExIT: llamarlo así sería atribuirse un mecanismo que no implementa. La compresión es
**extractiva y guiada por una proyección entrenada**.

## 3. Los cuatro defectos del instrumento, en el orden en que aparecieron

Este ticket se pasó más tiempo corrigiendo la balanza que pesando. Los cuatro defectos daban un
número publicable y falso.

### 3.1 La proyección sola no discriminaba: 0,4637 frente a 0,4689

Con la proyección como único criterio de relevancia:

```text
Afinidad máxima con pregunta real:   +0.4637
Afinidad máxima con ruido aleatorio: +0.4689   ← el ruido gana
```

Y los «mejores» pasajes eran los de **4, 6, 6 y 8 términos**: el coseno premia vectores dispersos.
Dos correcciones: un **mínimo real de términos por pasaje** (medido: el mínimo del corpus era 1 y la
mediana 21) y una puntuación **combinada**, cobertura IDF exacta más proyección con peso 0,25. La
cobertura no depende del tamaño del pasaje; la proyección aporta la generalización que la coincidencia
no tiene.

### 3.2 La latencia de 180 ms era el compresor, no el sistema

`comprimir` recalculaba la proyección de los **3 167 pasajes** en cada llamada, y tokenizaba cada
pasaje para calcular la cobertura. Se precomputa una vez al ajustar: **de 180 ms a 10 ms**, quince
veces menos.

### 3.3 El recall del 66 % era el número apareciendo en otro documento

El compresor se ajustaba con el split `train` y se medía sobre hechos de `test`. Los pasajes de
`test` no estaban en el índice, así que **el pasaje correcto no podía aparecer nunca**. El 66 % era
el número del hecho apareciendo en un pasaje de **otro** documento. La contradicción que lo delató:
el techo calculado daba 0 % y el recall 66 %.

La corrección es un método `indexar()` que añade documentos **sin reentrenar** el vocabulario ni la
proyección. El compresor aprende con `train` y comprime un corpus que incluye `test`, que es lo que
hará en producción.

### 3.4 El control negativo no controlaba: 100 % parafraseado

Con el techo arreglado, el compresor daba **100 % de recall con el 2 % del contexto**. Demasiado
bueno: el banco mide coincidencia léxica exacta, el caso más fácil para un TF-IDF. Se añadieron dos
controles, y el segundo destapó otro defecto:

- **Azar**: elegir pasajes al azar con el mismo presupuesto.
- **Paráfrasis**: la consulta sin sus términos raros ni los desconocidos. Daba **100 %**, que es
  imposible si la consulta ya no contiene la respuesta.

El motivo: `idf_completo.get(termino, 1.0)` daba a un término **desconocido** el peso **mínimo**,
cuando un término que no está en el corpus de entrenamiento es el más raro de todos. El número que
identificaba el hecho recibía el peso más bajo y la paráfrasis nunca lo quitaba. Corregido a
`idf_maximo`, el control empezó a discriminar.

## 4. Los resultados

Corpus: 105 documentos de entrenamiento, 10 de prueba indexados (**240 pasajes**), **12 hechos**
anclados a un número único en todo el corpus.

| Fracción del contexto | Recall | Azar | Parafraseado | Latencia |
| --- | --- | --- | --- | --- |
| **2 %** | **100 %** | 8,33 % | 91,67 % | 10 ms |
| **5 %** | **100 %** | 16,67 % | 91,67 % | 10 ms |
| **10 %** | **100 %** | 33,33 % | **100 %** | 16 ms |
| 25 % | 100 % | 66,67 % | 100 % | 17 ms |
| 50 % | 100 % | 83,33 % | 100 % | 18 ms |
| 100 % | 100 % | 100 % | 100 % | 16 ms |

**Lo que esto dice:**

1. Con el **10 % del contexto** se conserva el **100 %** de la capacidad de recuperación, **incluso
   con la consulta parafraseada**. Es una reducción del 90 % sin caída medible.
2. El **azar** necesita el **100 %** del contexto para llegar al 100 %. La diferencia entre compresor
   y azar con el 2 % del contexto es de **100 % frente a 8,33 %**: doce veces.
3. La **paráfrasis** es donde el compresor de verdad se ve: al 2 % y al 5 % cae a 91,67 % y necesita
   el 10 % para recuperar el 100 %. Es decir, **la coincidencia léxica ayuda, pero el compresor no
   depende sólo de ella**.

El criterio del ticket era «≥30 % de reducción con caída de F1 ≤5 %». Medido: **90 % de reducción con
0 % de caída en el 100 % del recall** al 10 %. Se cumple con margen, **pero midiendo recall de
pasaje, no F1 de una respuesta generada** (§5.1).

## 5. Lo que estos números no dicen

1. **No se midió F1 de una respuesta generada, se midió recall de pasaje.** Son cosas distintas: que
   el pasaje correcto esté en el contexto comprimido es **necesario** para que la célula acierte, no
   es **suficiente**. Un LLM de 0,5 B puede tener el pasaje delante y equivocarse igual. El criterio
   del ticket habla de F1 y lo que hay es su condición previa; decirlo es parte del resultado.
2. **Doce hechos son pocos.** El recall se mueve en pasos de 8,33 puntos y no hay intervalo de
   confianza. Un banco de 100 hechos afinaría la curva entre el 2 % y el 10 %, que es la zona donde
   el compresor pasa de 91,67 % a 100 % parafraseado.
3. **El banco mide coincidencia léxica, y por eso los controles son obligatorios.** Sin el azar y la
   paráfrasis, publicar «100 % con el 2 %» habría sido la tercera cifra engañosa de este prompt.
4. **El entrenamiento usó el documento como positivo, no una pregunta real.** El corpus no trae
   preguntas, así que «pasajes del mismo documento se parecen» es una aproximación. Es una señal
   débil y explica que la proyección sola no discriminara (§3.1).
5. **Los términos son términos normalizados, no tokens del tokenizador del LLM.** La unidad de coste
   del módulo cuenta palabras sin acentos ni vacías. Sirve para comparar dos configuraciones del
   mismo compresor; comparar contra el precio real de una API exigiría el tokenizador del modelo.
6. **El coste de entrenamiento es de 4 s en CPU y sólo se paga una vez.** Si el vocabulario cambia
   —documentos nuevos— hay que reajustar. Con `indexar()` no, pero con términos nuevos sí.

## 6. Qué combinación hace este módulo, y qué propiedad aparece

Toma el **perfil medido** de una célula (ticket 2: cuánto puede leer sin degradarse) y el **presupuesto
de contexto** que ese perfil impone, y devuelve el contexto reducido a ese presupuesto.

Aislado, el perfil sólo describe una célula. Aislado, el compresor sólo reduce texto. Juntos permiten
algo que ninguno puede: **que una célula de 0,5 B reciba contexto de un tejido grande sin que el
tejido tenga que saber qué tamaño tiene la célula**. El presupuesto deja de ser una constante global y
pasa a ser una propiedad del receptor: la célula lenta y corta recibe poco contexto, la célula grande
recibe más, y **el tejido no cambia de forma**.

## 7. Lo que este ticket deja abierto

- **No hay integración con el plano de control.** `Comprimir` existe y se mide; nada en `hecate-node`
  llama a este módulo. Cablearlo exige transportar el contexto por gRPC y un campo nuevo en el
  contrato, que es un cambio de protocolo.
- **El presupuesto no sale todavía del `ExpertProfile`.** Hoy es un número que pasa el llamador. El
  paso siguiente es que `presupuesto = f(perfil.latencia_p50_ms, perfil.vram_gb)` y eso pertenece a la
  cascada (T6), que es donde el coste entra en la decisión.
- **La compresión es extractiva, no abstractiva.** No reescribe ni resume: elige. Un resumen real
  necesitaría un modelo generador, y con 0,5 B la calidad del resumen sería peor que el contexto
  original.
- **El banco de hechos se genera automáticamente y es pequeño.** Merece un banco escrito a mano con
  preguntas que un humano haría, no frases copiadas del documento.
