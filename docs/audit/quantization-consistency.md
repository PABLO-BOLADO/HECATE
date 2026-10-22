# Auditoría de consistencia de cuantización

La pregunta era: *«añade un test que compare la salida de una capa cuantizada en Rust con la
misma capa cuantizada en Python sobre el mismo input»*.

**Ese test, tal cual, no tenía sentido, y decirlo es el hallazgo principal de este
documento.**

---

## 1. Hecho básico: HECATE cuantiza sólo en Python

Una búsqueda de `quantize`, `dequantize`, `pack_int4`, `unpack` en
`crates/mesh-scheduler/src/*.rs` no devuelve **nada**. En Rust:

- `mesh_scheduler::ModelZoo` **describe** variantes: id, cuantización declarada, huella en GB,
  precisión esperada, tarea.
- Existen `ModelZoo::from_path`, `from_json`, `to_json`, `register`, `validate`,
  `feasible_measured`, `variants_for_task` y `by_id`.
- La cuantización real —códigos int4, empaquetado de nibbles, ternario de 2 bits— vive
  **sólo** en `python/hecate/model_zoo/quantization.py`, y es torch quien la ejecuta.

Comparar «la capa cuantizada en Rust» con «la capa cuantizada en Python» sería comparar una
implementación con la nada. Escribir un cuantizador en Rust para poder compararlo no sería
auditar: sería añadir una segunda fuente de verdad al producto, que es justo lo contrario de lo
que la fase pide.

### Lo que sí se puede verificar (y se verificó)

Que **el algoritmo de Python hace hoy lo que decía hacer ayer**. Eso es lo que de verdad se
rompe sin que nadie lo note: alguien cambia `torch.round` por otro redondeo, toca el tamaño de
grupo, invierte el orden de los nibbles, y la cuantización sigue «funcionando» con otra
semántica. El zoo seguiría declarando las mismas huellas y el modelo saldría distinto.

La forma de fijarlo: **congelar la salida en un fixture y exigir que una reimplementación
independiente la reproduzca**. La reimplementación independiente vive en Rust, en el crate de
tests, no en el producto.

```
scripts/emit_quant_fixture.py  →  tests/fixtures/quantization-parity.json
                                          ↓
tests/rust/tests/quantization_parity.rs  →  reimplementa y compara
```

Así el test hace exactamente lo que se pedía —comparar Rust contra Python sobre el mismo
input, exigiendo una diferencia menor que un épsilon documentado— sin inventar un cuantizador
de producción.

---

## 2. El fixture

Generado por `scripts/emit_quant_fixture.py` (semilla fija `20260214`, reproducible byte a
byte):

- Matriz `4 × 72` de `f32`.
- 72 columnas **no** es múltiplo de 32 (grupo) ni de 4 (empaquetado ternario): obliga a
  ejercitar el relleno de los dos empaquetados, que es donde un cambio de algoritmo rompe sin
  hacer ruido.
- Un grupo casi nulo (`1e-9`) para disparar el `clamp(min=1e-8)` de la escala.
- Un valor `-41.0` y otro `19.5` para que el paso de cuantización sea grande y el error de
  reconstrucción no sea trivialmente cero.

Contiene, para int4 y para ternario: bytes empaquetados en hexadecimal, escalas, códigos
desempaquetados y tensor reconstruido, además de la descripción del algoritmo
(`int4_min`, `int4_max`, `group_size`, `rounding: round-half-to-even`,
`nibble_order: high_nibble_first`, `ternary_threshold: 0.5 × media(|fila|)`).

---

## 3. El test de paridad

`tests/rust/tests/quantization_parity.rs` reimplementa desde cero, en Rust:

| Función | Espeja en Python |
| --- | --- |
| `quantize_int4` | `quantize_int4` (máximo por grupo con suelo `1e-8`, paso `máx/7`, `round_ties_even`, saturación `[-8,7]`) |
| `pack_int4` / `unpack_int4` | `pack_int4` / `unpack_int4` (dos por byte, alto primero, desplazamiento de `-8`) |
| `dequantize_int4` | `dequantize_int4` (escala por grupo) |
| `quantize_ternary` | `quantize_ternary` (umbral `0.5 × media( | fila | )`) |
| `pack_ternary` / `unpack_ternary` | `pack_ternary` / `unpack_ternary` (cuatro por byte, 2 bits) |

`torch.round` redondea **al par más cercano**; `f32::round()` en Rust redondea alejándose del
cero. El test usa `round_ties_even()` a propósito: si alguien «simplifica» a `round()`, los
códigos cambian en los empates y el test lo detecta.

### Resultado medido

| Comparación | Resultado |
| --- | --- |
| Bytes empaquetados int4 | **idénticos** (comparación exacta) |
| Códigos int4 desempaquetados | **idénticos** (comparación exacta) |
| Escalas int4 | tolerancia relativa `1e-6` |
| Tensor int4 reconstruido | discrepancia máxima **0.0** |
| Bytes empaquetados ternarios | **idénticos** |
| Tensor ternario reconstruido | discrepancia máxima **4.77 × 10⁻⁷** |

El épsilon documentado es `1e-4` para valores y `1e-6` relativo para escalas. La discrepancia
real es **cero** en int4 y **un ulp de `f32`** en ternario, lo que confirma que las dos
implementaciones hacen la misma aritmética y que el épsilon sólo absorbe el orden de las
operaciones, no un desacuerdo.

Nótese lo que **no** se relaja: los bytes y los códigos se comparan exactamente. Un solo nibble
intercambiado movería un valor un paso entero de cuantización, muy por encima del épsilon, pero
comparar los bytes lo detecta antes y señala la causa.

---

## 4. La garantía de calidad del formato

`the_reconstruction_error_is_the_one_the_format_promises` no compara lenguajes: comprueba que
el error int4 no se ha degradado.

| Métrica | Valor medido | Umbral |
| --- | --- | --- |
| Error absoluto máximo | **2.8321** | ≤ 3.0 |
| Error cuadrático medio (RMS) | **0.7122** | ≤ 1.5 |
| Bytes int4 | 192 (de 288 `f32` = 1 152 B) | — |
| Bytes ternarios | 72 | — |

El paso de cuantización es `41 / 7 ≈ 5.86`, así que un error máximo de ~2.93 es el techo
teórico del formato: 2.832 está donde debe. La compresión es 6× en int4 (1152 → 192 B) y 16× en
ternario (1152 → 72 B), contando sólo los códigos.

---

## 5. Cargar una variante que no existe falla de forma clara

### Rust

`a_nonexistent_variant_cannot_be_loaded`:
`ModelZoo::hecate_reference()` devuelve `Some` para `ncm-chat-int4` y **`None`** para
`"no-existe"`, `""` y `"NCM-CHAT-INT4"` (los identificadores distinguen mayúsculas).

### Python — se corrigió un fallo real

`DeviceAwareModelZoo.load_variant(variant)` **no comprobaba el catálogo**. Construía un módulo
perfectamente funcional a partir de los metadatos que le pasaran, aunque esos metadatos no
existieran en el zoo. El fallo aparecía mucho después, como un tensor del tamaño equivocado en
mitad de una inferencia.

Corrección en `python/hecate/model_zoo/selector.py`:

```python
known = self.zoo.by_id(variant.variant_id)
if known is None:
    available = ", ".join(sorted(item.variant_id for item in self.zoo.variants))
    raise ModelZooError(
        f"la variante {variant.variant_id!r} no está en el catálogo; disponibles: {available}"
    )
if known != variant:
    raise ModelZooError(
        f"la variante {variant.variant_id!r} no coincide con la del catálogo: se pidió "
        f"{variant.quantization.value} y el catálogo declara {known.quantization.value}"
    )
```

El mensaje **lista las variantes disponibles**: un error que obliga a abrir el código para
saber qué nombres son válidos no es un error claro.

Pruebas: `test_an_unknown_variant_fails_loudly_instead_of_building_anything` y
`test_a_variant_that_contradicts_the_catalog_is_rejected`, que además comprueban que un fallo
**no deja la caché sucia**.

### `examples/model-zoo.json` es la única fuente de verdad

| Comprobación | Dónde |
| --- | --- |
| el catálogo del fichero coincide con el de referencia | `test_catalog_from_the_versioned_file_matches_the_reference` (Python) |
| Rust y Python leen el mismo catálogo | `test_catalog_is_the_same_in_both_planes` (Python) |
| ida y vuelta JSON estable | `test_catalog_json_roundtrip` |
| contenido degenerado rechazado | `test_catalog_rejects_degenerate_content` |
| el fichero se regenera con `zoo --emit` | `docs/data-architecture/model-zoo.md` |

No se encontró ninguna variante declarada en código que no esté en el fichero.

---

## 6. El fixture no puede quedarse obsoleto en silencio

Un fixture congelado es un pasivo si nadie lo regenera. Por eso `scripts/verify.sh` tiene un
paso propio:

```
[6/11] paridad de cuantización · el fixture coincide con el algoritmo de Python
  $PY scripts/emit_quant_fixture.py --check
```

`--check` recalcula el fixture y lo compara con el que está en disco. Si el algoritmo de Python
cambia y el fixture no se regenera, el paso falla **antes** de que el test de paridad de Rust
pueda dar un falso verde comparando dos cosas viejas.

Flujo cuando el cambio es intencionado:

```bash
python scripts/emit_quant_fixture.py            # regenerar
git diff tests/fixtures/quantization-parity.json  # revisar el cambio de semántica
cargo test -p mesh-integration-tests --test quantization_parity
```

---

## 7. Lo que este test **no** cubre

- **Calidad de la cuantización** (cuánto se degrada la perplejidad). Eso es
  `test_int4_packing_halves_the_memory_and_keeps_the_error_bounded` y las pruebas del zoo, no
  la paridad entre lenguajes.
- **Cuantización de capas completas** (`QuantizedLinear`, `VariantTransformer`). El fixture
  trabaja sobre matrices de pesos, no sobre módulos: un cambio en cómo se encadenan las capas
  cuantizadas no lo detectaría. Se anota como deuda.
- **Aritmética de la inferencia cuantizada en el plano de datos.** No hay kernel int4 propio;
  se descomprime a `f32` y se multiplica. Comparar eso con Rust tampoco tendría con el qué.
- **Deriva entre `examples/model-zoo.json` y las capacidades reales de los nodos.** Cada nodo
  decide con `fits_measured` sobre su propio perfil, y tres de los cuatro nodos objetivo siguen
  sin perfilar (`docs/benchmarks/hardware-real.md`).

---

## Estado

| Elemento | Estado |
| --- | --- |
| `the_fixture_describes_the_algorithm_that_python_runs` | ✅ |
| `rust_reproduces_the_python_int4_bytes_exactly` | ✅ (bytes y códigos idénticos) |
| `rust_reproduces_the_python_int4_dequantized_tensor` | ✅ (discrepancia 0.0) |
| `rust_reproduces_the_python_ternary_bytes_and_tensor` | ✅ (discrepancia 4.77e-7) |
| `the_reconstruction_error_is_the_one_the_format_promises` | ✅ |
| `a_nonexistent_variant_cannot_be_loaded` | ✅ |
| `test_an_unknown_variant_fails_loudly_instead_of_building_anything` | ✅ |
| `test_a_variant_that_contradicts_the_catalog_is_rejected` | ✅ |
| `scripts/emit_quant_fixture.py --check` en `verify.sh` | ✅ |
