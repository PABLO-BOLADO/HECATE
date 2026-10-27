# 01 · NCM frente a difusión y frente a tokenización autorregresiva

> **Pregunta que responde este documento:** ¿qué es NCM exactamente, en qué se diferencia de la
> difusión y de la tokenización autorregresiva, y qué de todo eso está implementado hoy en HECATE?
>
> **Estado de las citas.** Ninguna referencia bibliográfica de este documento se ha podido
> verificar contra una base de datos en esta sesión (sin acceso a red). Se marca cada afirmación
> como `[REPO]` (verificada leyendo el código del repositorio, con ruta y línea), `[BRIEFING]`
> (viene del resumen de investigación del encargo, sin verificar) o `[HIPÓTESIS]` (inferencia
> propia que necesita experimento). **No se debe publicar una cita `[BRIEFING]` como si fuera
> `[REPO]`.**

---

## 1. Tres arquitecturas, tres formas de generar

La confusión que este documento deshace es tratar «NCM», «difusión» y «tokenización» como
sinónimos aproximados de «modelo generativo». No lo son: se diferencian en **qué unidad se
predice y cuántas unidades se predicen por paso**.

| Eje | Autorregresivo denso (LLM clásico) | Difusión de texto | NCM (`[BRIEFING]`) |
| --- | --- | --- | --- |
| Unidad | token de un vocabulario BPE | token (o tramo enmascarado) sobre la secuencia completa | **código de un nivel** de un tokenizador VQ-VAE residual multiescala |
| Qué se predice por paso | **un** token | **todos** los tokens, con ruido decreciente, durante $T$ pasos | **todos los códigos de un nivel**, sin ruido, en un paso |
| Nº de pasos | $L$ (uno por token) | $T$ iteraciones sobre la secuencia entera | $S$ (uno por nivel), con $S \ll L$ |
| Cómo se corrige | no se corrige: es causal | refinamiento iterativo global | no se corrige: cada nivel añade detalle al anterior |
| Coste dominante | $L$ evaluaciones del modelo | $T$ evaluaciones del modelo | $S$ evaluaciones del modelo |

Formulado como regla: **el autorregresivo paraleliza dentro de un token y serializa por token;
la difusión serializa por paso pero paraleliza sobre toda la secuencia; NCM serializa por nivel
y paraleliza dentro del nivel.** `[BRIEFING]`

### 1.1 NCM no es difusión

Tres diferencias que se pueden comprobar sin creer a nadie:

1. **No hay proceso de ruido.** La difusión de texto define un *forward process* que corrompe la
   secuencia y el modelo aprende a invertirlo. En NCM no hay variable de tiempo $t$, no hay
   schedule de ruido y no hay máscara de desenmascarado. La generación es determinista nivel a
   nivel. `[BRIEFING]`
2. **No se refina la secuencia completa.** La difusión re-evalúa **todos** los tokens en cada
   iteración, incluidos los que ya estaban bien. NCM, una vez emitido un nivel, no vuelve a él:
   el nivel siguiente solo aporta corrección de detalle. `[BRIEFING]`
3. **El número de pasos lo fija la jerarquía del tokenizador, no un hiperparámetro de muestreo.**
   En difusión, $T$ es una decisión de inferencia (más pasos, más calidad, más coste). En NCM,
   $S$ es una propiedad del tokenizador entrenado. `[BRIEFING]`

### 1.2 NCM no es tokenización clásica

| Aspecto | BPE / SentencePiece | NCM (`[BRIEFING]`) |
| --- | --- | --- |
| Vocabulario | uno, plano, aprendido por frecuencias | **varios codebooks anidados, uno por nivel** |
| Decodificación | concatenación de piezas de texto | **suma de centroides**, no hay texto intermedio |
| Granularidad | única | **gruesa → fina**; el nivel temprano captura estructura, el tardío captura detalle |
| Regularización de niveles | no existe | **nested dropout**: los niveles tardíos se descartan durante el entrenamiento para que los tempranos no dependan de ellos |
| Representación | discreta, pero de superficie | discreta y **jerárquica**: el código de un nivel solo tiene sentido junto a los anteriores |

La consecuencia arquitectónica es la que importa para un sistema distribuido: **con BPE todos
los tokens cuestan lo mismo; con NCM los niveles tempranos concentran la información y los
tardíos son refinamiento.** Eso es exactamente lo que justifica replicar la cabeza y repartir la
cola (`docs/ncm.md:19`), y es un argumento que en un LLM denso no se sostiene.

### 1.3 Resultados reportados

Según el resumen del encargo `[BRIEFING]`, sin verificación en esta sesión:

- **10–31× más rápido** que difusión fuerte.
- **4–5× menos tokens de entrenamiento**.
- Calidad competitiva en LM1B, OpenWebText y XSum.

**Cómo se debe citar esto en el repo.** No como cifra propia. La forma honesta, coherente con
`docs/benchmarks/` (donde todo lo no medido se marca `NO`), es:

> «NCM reporta 10–31× frente a difusión y 4–5× menos tokens de entrenamiento
> (`[BRIEFING]`, sin replicar aquí). HECATE **no** ha medido ninguna de las dos cosas.»

Si alguna vez se quiere una cifra propia, el experimento mínimo es: mismo tokenizador, mismo
conjunto de datos, medir **tokens de entrenamiento hasta convergencia** y **latencia por trama
generada** en este equipo. Se marca `[HIPÓTESIS]` hasta entonces.

### 1.4 Implementación de referencia y licencia

`HazyResearch/ncm` `[BRIEFING]`, con:

- `models/vqvae.py` — tokenizador residual multiescala.
- `models/quant.py` — cuantización, codebooks y (presumiblemente) nested dropout.

**Qué es reutilizable y bajo qué licencia — sin verificar.** El encargo no aporta la licencia del
repositorio de referencia y esta sesión no puede consultarla. **No se debe asumir MIT ni Apache.**
La regla que se propone adoptar (y que hay que escribir en el ADR de la fase C) es:

1. **No se copia código de referencia.** Se lee la especificación y se reimplementa en
   `python/hecate/ncm_tokenizer/`, que ya es MIT por ser parte de HECATE.
2. Antes de copiar una sola línea: comprobar la licencia del repo de referencia y anotarla en
   `docs/research/README.md`. Si es copyleft incompatible con MIT, se reimplementa.
3. `models/quant.py` y `models/vqvae.py` sirven como **oráculo de contraste** (comprobar que dos
   implementaciones dan los mismos códigos sobre la misma entrada), no como dependencia.

---

## 2. Auditoría del `ncm_transformer` actual contra la especificación

Esto es lo que se puede afirmar con evidencia `[REPO]`. **El resultado es que HECATE no implementa
NCM: implementa dos piezas reales —un cuantizador residual y un fragmento de transformer denso—
que no están conectadas entre sí y a las que les falta justo lo que define a NCM.**

### 2.1 Qué hay de verdad

| Elemento | Estado | Evidencia |
| --- | --- | --- |
| Cuantización vectorial **residual** por etapas | **Implementado** | `python/hecate/ncm_tokenizer/tokenizer_wrapper.py:316-330` (`encode_frames` encadena `residual`), `:178-182` (cálculo del residuo), `:332-349` (`decode_codes` suma centroides) |
| Vecino más cercano exhaustivo | Implementado | `tokenizer_wrapper.py:159-176` (`torch.cdist(...).pow(2)`) |
| Actualización de centroides + reinicio de códigos muertos | Implementado (k-means online) | `:202-231` |
| Métricas de uso del libro | Implementado | `:233-243`, `:421-434` |
| Persistencia con formato versionado | Implementado | `:436-507` |
| Fragmento transformer ejecutable (pre-norm + atención causal + SwiGLU) | Implementado | `ncm_transformer/layer_fragment.py:146-179`, `:239-266` |
| Contrato de bytes `f32` LE validado a ambos lados | Implementado | `dataplane/service.py:120-167`, `mesh-proto/src/lib.rs:185` |

### 2.2 Qué es solo el nombre

| Elemento prometido | Realidad | Evidencia |
| --- | --- | --- |
| «VQ-VAE» | **No hay VAE.** No existe encoder ni decoder neuronales; el codebook es `nn.Parameter` con `requires_grad=False` (`:146`), `update` va bajo `@torch.no_grad()` (`:201`) y **no hay ni un `backward()` en el fichero** | `tokenizer_wrapper.py:125-243` |
| Pérdida de reconstrucción | No existe | ídem |
| Pérdida de compromiso | **No existe.** `commitment` se reutiliza como *intensidad de resiembra de códigos muertos* (`:226-230`), semántica distinta | `:81-82`, `:213-216` |
| «EMA» (docstring `:187-190`) | Paso fijo `learning_rate`, y `counts` **no** interviene en la actualización, solo en telemetría | `:222-225` |
| **Libros anidados / multi-escala / coarse-to-fine** | **No existe.** Todas las etapas comparten `frame_dim` y `codebook_size` (`:272-276`). El único refinamiento es la suma de residuos | `:259-276` |
| **Nested dropout / level dropout** | **No existe.** La única aparición de «dropout» en todo `python/hecate/**` es `dropout_p=0.0` en la atención | `layer_fragment.py:172` |
| **Generación nivel a nivel con todos los códigos de un nivel en paralelo** | **No existe.** El transformer no genera nada: es una función `activaciones → activaciones` bajo `@torch.no_grad()` (`:238`) | `layer_fragment.py:239-266` |
| Cabeza de salida / embeddings | **No existen.** No hay `nn.Linear` a vocabulario ni a códigos, no hay `argmax`, no hay bucle de decodificación | `layer_fragment.py` completo |
| Lógica de codebook o de difusión en el transformer | **Cero de ambas.** Importa solo `torch`, `Tensor`, `nn`, `functional` | `layer_fragment.py:21-28` |
| Conexión tokenizador ↔ transformer | **No existe.** `layer_fragment.py` no importa nada de `hecate.ncm_tokenizer`; nada convierte `[N,3]` códigos en `[tokens,24]` activaciones | ídem |
| Concepto de «nivel» en el código | **Ausente.** 0 ocurrencias de `level`/`nested` fuera de `kv/cachegen.py` | búsqueda en `python/hecate/**` |
| El tokenizador participa en la inferencia | **No.** Se instancia por nodo (`service.py:211-213`) y solo se consulta para publicar `vocab_size`/`frame_dim` (`:245-246`, `:291-292`). `Forward` recibe bytes `f32` | `service.py:324-387` |

### 2.3 Dos contradicciones numéricas concretas

1. **Vocabulario efectivo.** El código define `vocab_size = codebook_size * num_stages`
   (`tokenizer_wrapper.py:100-102`) → **96** con los valores por defecto. `docs/ncm.md:55-58`
   afirma $K^S$ = **32 768**. El propio validador usa la exponencial para el tope de 64 bits
   (`:96`), así que **el docstring y la propiedad se contradicen dentro del mismo fichero**, y lo
   que se publica por gRPC es el producto: **96** (`service.py:292`).
   - Cuál es el correcto **depende del diseño**: si las etapas son independientes y el código es
     la tupla $(k_1,\dots,k_S)$, el espacio real es $K^S$ y `vocab_size` debería ser la
     exponencial. Si lo que se publica es «cuántos símbolos emite el tokenizador por trama», el
     producto es correcto y el nombre `vocab_size` es el equivocado. **Es una decisión de diseño,
     no un bug de una línea**: cae dentro de la fase C.
2. **`docs/ncm.md` documenta una API que no existe.** `:62,71` citan `NcmTokenizer.train()`
   (la real es `train_codebooks` `:377` / `train_text` `:416`); `:75-77` citan `to_json()` /
   `from_json()` y ficheros `*.vqvae` (la persistencia real es `save`/`load`/`to_bytes`/
   `from_bytes` con `torch.save` / `torch.load`, `:436-507`); `:6` habla de «reconstruir con una
   torre de bloques transformer», que no existe.

### 2.4 Qué falta exactamente para que sea NCM

Lista ordenada por dependencia. **Ninguna de estas piezas es un cambio de nombre: son código.**

| # | Pieza que falta | Dónde iría | Qué la hace verificable |
| --- | --- | --- | --- |
| C1 | **Codebooks de distinta granularidad por nivel** (hoy son homogéneos) | `ncm_tokenizer/tokenizer_wrapper.py:259-276` | El nivel 1 debe reconstruir grueso y el nivel $S$ el residuo fino; medir error por nivel y comprobar monotonía decreciente |
| C2 | **Nested dropout** al entrenar | ídem, en `train_codebooks` | Con los niveles $>k$ descartados en inferencia, la calidad debe degradar **gradualmente**, no colapsar |
| C3 | **Encoder / decoder o, alternativamente, renombrar** | `ncm_tokenizer/` | Si no hay encoder aprendido (hoy el «frontend» son bytes normalizados, `:294-306`), **el nombre VQ-VAE es incorrecto** y hay que decirlo en `docs/ncm.md` |
| C4 | **Cabeza de predicción de códigos por nivel** | `ncm_transformer/` (no existe) | Dado el prefijo y los niveles $<k$, predecir los códigos del nivel $k$; métrica: accuracy por nivel |
| C5 | **Puente códigos → activaciones** | nuevo módulo | Convertir `[N,S]` códigos en `[tokens, d_model]`; hoy no hay nada y las dimensiones ni siquiera coinciden (16 vs 24, §2.2) |
| C6 | **Bucle de generación nivel a nivel** | nuevo módulo | $S$ pasos, todos los códigos de un nivel en un paso; medir tokens/s y compararlo con un autorregresivo del mismo tamaño |

**Criterio de salida de la auditoría:** `docs/ncm.md` deja de describir una arquitectura que el
código no implementa, **o** el código implementa C1–C6. Cualquier estado intermedio hay que
declararlo en el propio `docs/ncm.md` con una marca de estado por sección. Eso es la fase C del
plan (`07-implementation-plan.md`).

---

## 3. Consecuencia para HECATE

1. **El argumento de negocio del reparto por capas no depende de que NCM esté implementado.**
   `docs/ncm.md:19` justifica replicar la cabeza porque las primeras capas concentran información.
   Ese argumento es válido para **cualquier** transformer con esa asimetría, y de hecho
   `docs/hardware-agnosticism.md:37` ya admite que el reparto real es por capas y por nodo. Pero
   si el documento sigue afirmando «NCM» cuando el código es un transformer denso, **el argumento
   se apoya en una premisa falsa**. Daño reputacional mayor que el técnico.
2. **No se puede prometer velocidad de NCM.** Reportar 10–31× es legítimo si se cita
   `[BRIEFING]` y se dice que no se ha replicado. Publicarlo como propiedad de HECATE violaría la
   regla 2 de honestidad del proyecto.
3. **Lo que sí es diferencial y ya está medido:** la infraestructura. El contrato de bytes,
   el fragmento determinista, el LoRA con autograd real, la fusión con informe y la compresión KV
   (3,56×) son piezas verificadas. **La estrategia honesta es vender el sistema distribuido y
   declarar NCM como objetivo de la fase C, no como estado actual.**

---

## 4. Lo que este documento NO afirma

- No afirma que los papers citados existan; están marcados `[BRIEFING]`.
- No afirma que la licencia de `HazyResearch/ncm` permita reutilización.
- No afirma que la implementación actual sea incorrecta: afirma que **es otra cosa** y que el
  nombre la sobrevende.
- No propone ninguna cifra nueva de rendimiento. Las únicas cifras de este documento son las del
  repositorio, con ruta y línea.
