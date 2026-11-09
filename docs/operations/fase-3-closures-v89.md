# Acta de la fase 3 · El pool, medido por célula (T41–T51)

- **Ronda**: 89
- **Fase**: 3 de 6
- **Tickets**: 11 (T41–T51), todos `cerrado`
- **Estimado**: 8 h · **Real**: 6,0 h (−25 %)

## Lo que se hizo

Medir el **pool** célula a célula en vez de suponerlo, y decidir con la cifra delante. **Sin comprar
hardware** (R41) y **sin descargar nada** (R10).

## Los artefactos, uno por uno

| ticket | estado | artefacto | qué es | est. h | real h | desvío |
| --- | --- | --- | --- | --- | --- | --- |
| **T41** · contribución marginal por célula | `cerrado` | [`pool-marginal-v89.json`](../../examples/pool-marginal-v89.json) | quitar cada una y medir | 1,25 | 1,0 | −20 % |
| **T42** · cuál arrastra | `cerrado` | [`pool-v89.md`](../benchmarks/pool-v89.md) | `smollm2-135m`: 8/140 y 10 618 tokens | 0,50 | 0,5 | 0 % |
| **T43** · el pool de 2 con verificación | `cerrado` | [`pool-marginal-v89.json`](../../examples/pool-marginal-v89.json) | **63/140**, el máximo | 0,50 | 0,5 | 0 % |
| **T44** · los pools de 3 y de 4 | `cerrado` | [`pool-v89.md`](../benchmarks/pool-v89.md) | 61 y 61: bajan | 0,50 | 0,5 | 0 % |
| **T45** · el techo del pool actual | `cerrado` | [`pool-marginal-v89.json`](../../examples/pool-marginal-v89.json) | **63/140 = 0,4500** | 0,50 | 0,25 | −50 % |
| **T46** · el inventario de modelos | `cerrado` | [`model-inventory-v89.json`](../../examples/model-inventory-v89.json) | 7 GGUF, 6,15 GiB, leído del disco | 0,75 | 0,5 | −33 % |
| **T47** · la célula que estaba sin entrar | `cerrado` | [`pool-decision-1.5b-v89.json`](../../examples/pool-decision-1.5b-v89.json) | medida: **queda fuera**, Δ −3 | 1,50 | 1,5 | 0 % |
| **T48** · ¿falta una célula 3B? | `cerrado` | [`0171`](../adr/0171-celula-3b.md) | **no**: el pool se poda antes de crecer | 0,75 | 0,5 | −33 % |
| **T49** · la matriz A/B/C/D | `cerrado` | [`0171`](../adr/0171-celula-3b.md) | **degenerada**: 1 `Specialist`, no se mide (R76) | 0,75 | 0,25 | −67 % |
| **T50** · robustez al fallo | `cerrado` | [`pool-fallo-v89.json`](../../examples/pool-fallo-v89.json) | sobrevive el **92,5 %** | 0,50 | 0,5 | 0 % |
| **T51** · consolidar la fase 3 | `cerrado` | [`fase-3-closures-v89.md`](fase-3-closures-v89.md) | acta, preflight, commit y push | 0,50 | 0,5 | 0 % |

## Las cifras de la fase

| medición | valor |
| --- | --- |
| tareas × células | **140 × 6 = 840** filas reales, más **140** de la célula nueva |
| generaciones nuevas | **140** (una célula, R124; presupuesto 500) |
| pool de 1 | 59/140 |
| **pool de 2** | **63/140 — el máximo** |
| pool de 3 / 4 / 5 / 6 | 61 / 61 / 61 / **60** |
| células que **aportan** | **2** (`llama-3.2-3b` +3, `qwen2.5-3b` +2) |
| células que **arrastran** | **4** (−2 cada una) |
| techo del pool actual | **0,4500** |
| sobrevive al fallo de la mejor | **0,9245** |
| `qwen2.5-coder-1.5b` | 53/140 sola · **Δ −3** en el pool de 2 → **queda fuera** |

## El resultado, en una línea

**Más células es peor a partir de dos.** El pool de 2 resuelve 63 y el de 6 resuelve 60, porque el
voto iguala a la célula que acierta 59 con la que acierta 8.

## Dos cosas que hay que leer separadas

1. **`componen` y `aciertos` van en direcciones opuestas.** Con 2 células: 8 componen, 63 aciertan. Con
   6: **36 componen, 53 aciertan**. La métrica de contribuciones supervivientes **sube** mientras la
   resolución **baja**. Es la demostración más limpia del proyecto de que contar tejido no es contar
   aciertos.
2. **La célula nueva lo confirma con una sola fila:** al añadirla, `componen` **+12** y aciertos **−3**.

## Lo que se falsó, con su tabla

| predicción | criterio | medido | veredicto |
|---|---|---|---|
| **P2** (heredada) tejido ≥ mejor célula → versatilidad 0,5 | batir 59 en alguna categoría | el pool de 2 **iguala** 63 con selección y consenso | **no cumplida**: sin desacuerdo no hay tejido |

Con dos células las tres políticas empatan **exactamente** (63/63/63). No es un fallo del método: es
que **sin desacuerdo no hay nada que votar ni que verificar**. La verificación solo se separa del
consenso cuando hay pool ancho (53 vs 46 con 6 células), y ahí precisamente el pool ancho **pierde**
contra el estrecho.

## Los defectos del instrumento

1. **El inventario se generaba con una lista vacía** en `en_disco_y_fuera_del_arnes` (`any(... for
   nombre in ())` sobre una tupla vacía devuelve `False` siempre, y la comparación se hacía contra
   nada). Se corrigió normalizando nombres contra las células del arnés.
2. **`_medir_pool` cuenta tareas con al menos una célula del pool**, no tareas del banco: con pools
   podados el denominador **no cambia** (140 siempre), y eso es correcto aquí porque las seis células
   tienen las 140 tareas. Queda escrito por si un pool futuro no las tenga.
3. **Un `UnboundLocalError`** en las ablaciones de la fase 2 por leer un diccionario antes de
   asignarlo — ya corregido, se cita aquí porque el acta de esa fase lo documenta.

## Lo que la fase 4 hereda

**El pool de 2** —`llama-3.2-3b` + `qwen2.5-3b`— con **63 aciertos de 140**. La fase 4 mide la
verificación sobre los cuatro bancos compuestos del ítem.

**Y una advertencia que hay que llevar escrita:** los cuatro bancos compuestos declaran sus tareas con
ids que **no existen en ningún volcado de respuestas** (`X-…`, `CIEGO-…`). Si la fase 4 no encuentra
volcado para esas tareas, tendrá que medir con generaciones nuevas o cerrar la fase como
`propuesta_con_ADR` con el comando literal. **No se rellenará el hueco.**

## Verificación

```bash
.venv/Scripts/python.exe scripts/check-fase.py 3
.venv/Scripts/python.exe scripts/check-constancia.py --orden
.venv/Scripts/python.exe scripts/measure-pool-v89.py
.venv/Scripts/python.exe scripts/decide-pool-1.5b-v89.py
bash scripts/preflight.sh
```
