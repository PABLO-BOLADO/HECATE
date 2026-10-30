# Puntos de inyección de la NCM

> Dónde se puede interceptar la NCM sin reescribirla, qué cuesta cada punto y **qué cuatro
> cosas del diseño propuesto no eran ciertas**. Es la compuerta del harness adaptativo: si se
> codifica antes de leer esto, se construye el modelo equivocado.

Todo lo que sigue se leyó del árbol de la `v3.4.0`. Donde una firma se cita, la línea es la
del fichero actual.

---

## 0. Las cuatro premisas falsas, primero

La propuesta del harness se apoyo en cuatro afirmaciones sobre el código existente. Tres son
falsas y la cuarta es cierta a medias, y la corrección **cambia el diseño del harness**: sin
ella, la política `THROUGHPUT` no ahorraría el tiempo que promete.

### 0.1 Falsa: `forward_levels` no son los niveles de la NCM, y tampoco ahorra cómputo

La propuesta dice que la NCM encaja en un harness porque «su generación es coarse-to-fine por
niveles: puedes truncar niveles (menos calidad, más rápido)». Y el ticket apunta como «Punto A»
a `NcmLayerFragment.forward_levels(activations, levels)`.

Dos errores en una frase, y el segundo costó una ronda de tests descubrirlo:

1. **No son los niveles de la NCM.** Son tramos de profundidad del transformer. Lo dice su
   propio docstring, en `layer_fragment.py:371`:

   > «**No es** la predicción de códigos por niveles de la NCM del paper. Aquí no hay cabezas de
   > código, ni libros con granularidad distinta por nivel, ni *nested dropout*: sólo se corta la
   > profundidad. (…) llamar «NCM» a esto sería el tipo de exageración que este repositorio
   > documenta y evita.»

   Los niveles de verdad están en **otro** método, `generate_coarse_to_fine(activations,
   tokenizer, levels)`, en `NcmCodeHead` (`:659`) y en `NcmConditionedCodeHead` (`:1103`).

2. **Tampoco trunca la profundidad.** `levels` es la *granularidad de los puntos de control*, no
   la profundidad ejecutada: reparte los `num_layers` bloques en `levels` grupos contiguos y
   **ejecuta todos los bloques igual**. `forward_levels(x, 1)` hace el trabajo entero y devuelve
   un solo tensor; `forward_levels(x, n)` hace el mismo trabajo y devuelve `n`.

   El repositorio ya lo tenía escrito así en un test con el nombre puesto a propósito:
   `test_forward_levels_con_un_solo_nivel_ejecuta_todo_el_fragmento`
   (`tests/python/test_fragment.py:157`). Una primera versión de este documento lo llamó
   «truncar profundidad», que es exactamente el error que el test desmiente.

   Se midió para no dejarlo en interpretación: con `d_model=128`, 64 tokens y 6 bloques,
   `depth_levels=1` por `forward_levels` daba 2,58 ms y la profundidad completa 2,32 ms, es decir
   ninguna diferencia. Con la truncación de verdad, 1,16 ms contra 4,47 ms.

De ahí sale la pieza que faltaba: **`NcmLayerFragment.forward_depth(activations, blocks)`**, que
ejecuta sólo los `blocks` primeros bloques. Esa es la perilla que ahorra, y es la que usa el
harness.

**Consecuencia para el harness: hay dos perillas, no una.** `depth_levels` (cuántos bloques del
fragmento) y `code_levels` (cuántas etapas de código se reconstruyen). Se llaman parecido y
cuestan cosas distintas; confundirlas hace que la política mienta.

### 0.2 Falsa: `NcmCodeHead` no tiene `level_heads`

El ticket pide «Punto C: cambiar precisión en `NcmCodeHead.level_heads`». **Ese atributo no
existe en `NcmCodeHead`.** Tiene una sola proyección (`:617`):

```python
self.projection = nn.Linear(self.config.d_model, self.config.num_classes)
```

`level_heads` sí existe, pero en **`NcmConditionedCodeHead`** (`:874`), que es otra clase:

```python
self.level_heads = nn.ModuleList(nn.Linear(...) for level in range(self.config.num_stages))
```

La diferencia no es cosmética: `NcmCodeHead` predice **todas** las etapas en paralelo de una
sola pasada; `NcmConditionedCodeHead` predice **una cadena**, cada nivel condicionado al
anterior.

### 0.3 La más importante: truncar niveles NO acelera la cabeza paralela

De `NcmCodeHead.forward` (`:642`):

```python
flat: Tensor = self.projection(activations...)   # todos los logits, de una vez
return flat.reshape(*flat.shape[:-1], self.config.num_stages, self.config.codebook_size)
```

La proyección calcula `num_stages × codebook_size` logits **siempre**, en un solo matmul.
`generate_coarse_to_fine(levels=1)` de esta cabeza sigue pagando ese matmul entero: lo único que
ahorra es la reconstrucción de las etapas superiores, que es una suma de centroides.

| Cabeza | Truncar `code_levels` ahorra… | ¿Ahorra cómputo de predicción? |
| --- | --- | --- |
| `NcmCodeHead` (paralela) | la decodificación de las etapas altas | **No** |
| `NcmConditionedCodeHead` (cadena) | decodificación **y** predicción de los niveles altos | **Sí**, proporcional a los niveles que se dejan |

Por tanto **la política `THROUGHPUT` no puede prometer «menos niveles = más rápido» sin decir
en qué cabeza**. En la paralela, el ahorro de latencia de truncar niveles es marginal; el ahorro
real viene de `depth_levels`, que sí salta bloques.

Esto no invalida el harness: lo hace más útil, porque ahora sabe **cuál de las dos perillas
mueve la aguja según la cabeza que tenga delante**.

### 0.4 Falsa: el harness no puede escribir en el `--tap`

La propuesta dice que el harness «captura activaciones y las escribe en el tap para entrenar», y
que así «el tap y Telomerase se vuelven útiles».

**`--tap` vive en Rust**, en `crates/core/hecate-node/src/ingress.rs`: es un flag del ingress
que registra **consultas a pares** con `prompt`, `response`, `quality_score` y `source`. No
tiene campo de activaciones, y el harness corre en **otro proceso** (el plano de datos Python),
por debajo del ingress.

Y el ciclo tap→Telomerase **ya está cerrado** desde la `v3.2.0`: `telomerase/tap_adapter.py`
lee el JSONL, extrae pares y entrena. El harness no tiene que alimentarlo; tiene que **consumir**
los adaptadores que Telomerase produce. Es la dirección contraria.

Lo que sí puede hacer el harness, y es honesto: **devolver las activaciones capturadas en su
propia salida** para que quien lo llame decida qué hacer con ellas. Escribir un fichero desde el
plano de datos sería inventar un segundo tap con otro formato.

### 0.5 Cierta: el perfil de hardware existe, con otro nombre

`profile.vram_gb` es correcto **si** el perfil es `HardwareProfile` (`service.py:68`), que es el
que `PlaneSettings.hardware` declara. Ojo: `NodeCapabilityProfile` (`model_zoo/profiles.py:84`)
usa `gpu_vram_gb`. Son dos tipos distintos y el harness recibe el primero.

---

## 1. Los puntos de inyección, con firma real

### Punto A · Profundidad del fragmento

```python
# layer_fragment.py:396 — la perilla que ahorra
@torch.no_grad()
def forward_depth(self, activations: Tensor, blocks: int) -> tuple[Tensor, ...]

# layer_fragment.py:358 — puntos de control, NO ahorra
@torch.no_grad()
def forward_levels(self, activations: Tensor, levels: int) -> tuple[Tensor, ...]
```

- **Qué permite cambiar sin reentrenar**: cuántos bloques se ejecutan. `forward_depth(x, k)` para
  en el bloque `k` y no ejecuta el resto; `forward_levels(x, n)` ejecuta **todos** y sólo cambia
  cada cuántos bloques devuelve un tensor.
- **Qué no**: nada de los pesos, ni la dimensión de las activaciones.
- **Coste**: con `forward_depth` es real y proporcional a `blocks`. Con `forward_levels` es cero:
  no hay ahorro que repartir.
- **Contrapartida honesta**: truncar profundidad es una **aproximación**. La salida sólo coincide
  con `forward()` cuando `blocks == num_layers`. Quien la use tiene que declararlo, y el harness
  lo declara en `HarnessOutput.reason`.
- **Veredicto**: **era viable, pero no con la pieza que la propuesta señalaba.** `forward_depth`
  es nueva y se añadió en esta ronda, con su propio test de coincidencia bit a bit contra
  `forward()` a profundidad completa.

### Punto B · LoRA por *forward hook*

```python
# NcmLayerFragment.__init__ (layer_fragment.py:277)
self.blocks = nn.ModuleList(NcmBlock(self.config) for _ in range(self.config.num_layers))
```

Los `NcmBlock` tienen cinco `nn.Linear(..., bias=False)`: `qkv`, `out_proj`, `gate`, `up`,
`down` (`:229-234`). Todos con `requires_grad_(False)`.

- **Qué permite**: inyectar un delta `(B @ A) · x` sobre la salida de cualquier `Linear` **sin
  tocar el módulo**. Es el patrón de *forward hook* que la propuesta cita, y cumple la propiedad
  que promete: sin hook registrado, el coste es cero porque el hook no existe.
- **Qué no**: no hay ninguna clase LoRA en `NcmLayerFragment` que reutilizar. La propuesta
  acierta al anticiparlo: **el punto no existe y hay que crearlo**. La modificación mínima es un
  hook, no una reescritura de `NcmBlock`.
- **Veredicto**: **viable con una pieza nueva** (el hook), y es la forma menos invasiva.

### Punto C · Precisión de la cabeza de códigos

- **En `NcmCodeHead`**: una sola `self.projection`. Cambiar su `dtype` es una línea y es real.
- **En `NcmConditionedCodeHead`**: `self.level_heads`, un `ModuleList`; hay que recorrerlo.
- **Qué permite**: `fp16` real y medible. `int8` real con `torch.quantize_per_tensor`. `int4`
  **no** sin `torch.ao`, y esta casa no declara lo que no aplica.
- **Veredicto**: **viable para `fp16`/`fp32`/`int8`; `int4` se declara como no implementado.**

### Punto D · Captura de activaciones

- Ya existe la mitad: `forward_depth` devuelve un tensor por cada bloque ejecutado.
- **Lo que no existe** es escribirlas al `--tap` desde el plano de datos, y no debe existir
  (§0.4). Lo que el harness hace es **devolverlas en su salida**. Con `forward_depth` devuelve la
  salida de cada bloque ejecutado, que es información por capa y no por tramo.
- **Veredicto**: **viable devolviéndolas, no escribiéndolas.**

---

## 2. Lo que el harness puede y no puede prometer

| La propuesta decía | Lo que se puede sostener |
| --- | --- |
| «Truncar niveles = más rápido» | Cierto en `NcmConditionedCodeHead`; **marginal** en `NcmCodeHead`. El ahorro grande viene de `depth_levels`, y para eso hizo falta `forward_depth`: `forward_levels` no ahorraba nada |
| «Inyectar LoRA en `blocks[i]`» | Cierto con un *forward hook* nuevo; la clase no existe |
| «`int4` según VRAM» | `fp16`, `fp32` e `int8` sí; **`int4` declarado** |
| «El harness escribe en el tap» | **No.** Devuelve activaciones; el tap es de Rust y ya está cerrado con Telomerase |
| «A/B con `ReferenceEvaluator` mide calidad» | **No medible hoy**: con 9,65 % de recuperación de bytes el juez de texto puntúa ~0 con cualquier política. Lo medible es el error de reconstrucción de activaciones y la latencia |

Esa última fila es la que más importa para el ticket 5: **la tabla A/B de calidad no se puede
construir todavía**, y construirla daría dos ceros que parecen un resultado.

---

## 3. Qué se implementa, entonces

1. **`NcmAdaptiveHarness`** con **dos** perillas de nivel (`depth_levels`, `code_levels`), tres
   políticas, e inyección LoRA por hook.
2. **`NcmLayerFragment.forward_depth`**, la truncación que faltaba: sin ella `depth_levels` era
   un nombre que no ahorraba nada.
3. **Precisión aplicada de verdad** a la cabeza de códigos: `fp32`, `fp16`, `int8`. `int4`
   declarado.
4. **Captura devuelta**, no escrita.
5. **Dentro de `Forward`, sin RPC nuevo.** El harness se engancha en la RPC que ya existe: la
   política depende del nodo (su VRAM, que ya viaja en `NodeProfile`), no de la petición, así
   que un `ForwardGenerate` habría añadido superficie gRPC sin añadir capacidad. Se enciende con
   `--harness` y se afina con `--adaptation-policy`, `--harness-depth` y `--harness-budget-ms`.
   La RPC se cambia cuando haya un texto que merezca publicarse, y hoy la recuperación es del
   9,65 %.

Los cuatro primeros puntos son la corrección que este documento propone antes de escribir
código; el quinto cambió durante la implementación, cuando el test de integración demuestra que
la premisa del RPC nueva no era necesaria.
