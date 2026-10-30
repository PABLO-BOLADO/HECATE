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

### 0.1 Falsa: `forward_levels` no son los niveles de la NCM

La propuesta dice que la NCM encaja en un harness porque «su generación es coarse-to-fine por
niveles: puedes truncar niveles (menos calidad, más rápido)». Y el ticket apunta como «Punto A»
a `NcmLayerFragment.forward_levels(activations, levels)`.

**`forward_levels` trunca profundidad del transformer, no niveles de código.** Lo dice su
propio docstring, en `layer_fragment.py:358`:

> «**No es** la predicción de códigos por niveles de la NCM del paper. Aquí no hay cabezas de
> código, ni libros con granularidad distinta por nivel, ni *nested dropout*: sólo se corta la
> profundidad. (…) llamar «NCM» a esto sería el tipo de exageración que este repositorio
> documenta y evita.»

Los niveles de verdad están en **otro** método, `generate_coarse_to_fine(activations,
tokenizer, levels)`, en `NcmCodeHead` (`:659`) y en `NcmConditionedCodeHead` (`:1103`).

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
self.level_heads = nn.ModuleList(
    nn.Linear(...) for level in range(self.config.num_stages)
)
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
# layer_fragment.py:358
@torch.no_grad()
def forward_levels(self, activations: Tensor, levels: int) -> tuple[Tensor, ...]
```

- **Qué permite cambiar sin reentrenar**: cuántos bloques se ejecutan (el fragmento reparte
  `num_layers` en `levels` tramos contiguos y devuelve la salida de cada tramo).
- **Qué no**: nada de los pesos, ni la dimensión de las activaciones.
- **Coste**: real y proporcional. `levels=1` ejecuta `num_layers` bloques igualmente —el primer
  tramo es el que corresponde a `1`, no uno solo—, así que el ahorro aparece en `levels <
  num_layers`, no en el valor absoluto. El docstring lo dice: el último tensor coincide byte a
  byte con `forward()` cuando `levels == num_layers`.
- **Veredicto**: **viable tal cual.** Es la perilla que de verdad ahorra cómputo.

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

- Ya existe la mitad: `forward_levels` devuelve la activación de cada tramo.
- **Lo que no existe** es escribirlas al `--tap` desde el plano de datos, y no debe existir
  (§0.4). Lo que el harness hace es **devolverlas en su salida**.
- **Veredicto**: **viable devolviéndolas, no escribiéndolas.**

---

## 2. Lo que el harness puede y no puede prometer

| La propuesta decía | Lo que se puede sostener |
| --- | --- |
| «Truncar niveles = más rápido» | Cierto en `NcmConditionedCodeHead`; **marginal** en `NcmCodeHead`. El ahorro grande viene de `depth_levels` |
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
2. **Precisión aplicada de verdad** a la cabeza de códigos: `fp32`, `fp16`, `int8`. `int4`
   declarado.
3. **Captura devuelta**, no escrita.
4. **El RPC `ForwardGenerate` no se añade en esta ronda**: cambiar el contrato gRPC toca
   `proto/hecate.proto`, los stubs de Python y la ruta del worker en Rust. El harness es útil y
   verificable desde Python hoy; el contrato se cambia cuando haya un texto que merezca
   publicarse, y hoy la recuperación es del 9,65 %.

Los tres últimos puntos son la corrección que este documento propone antes de escribir código.
