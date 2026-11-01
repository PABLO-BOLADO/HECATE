# Los números de política, re-medidos: la línea base estaba mal elegida

> Ticket 11 del prompt 57. **El margen disponible cae de 0,1240 a 0,0509**, y la causa principal no
> es el juez: es que la constante contra la que se comparaba ya no es la mejor.

## Lo que se puede y lo que no se puede recalcular

La **selección** de `utility_matching` no depende del juez: se calcula con los perfiles de célula
(GFLOPS, VRAM) y los requisitos de la tarea, y no mira la calidad de la respuesta. Lo que cambia con
el juez es **la nota de la respuesta elegida**.

| Política | Selección | ¿Recalculable aquí? |
| --- | --- | --- |
| Constante | fija (una célula siempre) | **sí** |
| Azar top-2 | aleatoria con semilla | **sí** |
| Oráculo | elige la mejor por tarea | **sí** |
| `utility_matching` | la calcula el router en Rust | **no** — se publica su cota |

## Las cifras

Corte 0,7. Notas medias por célula con el juez nuevo:

```text
qwen2.5-3b          0,5645   ← la mejor constante
llama-3.2-3b        0,4578   ← la que se usaba como constante
qwen2.5-coder-0.5b  0,4109
qwen2.5-0.5b        0,4015
smollm2-360m        0,3748
smollm2-135m        0,2860
```

| Política | Nota | |
| --- | ---: | --- |
| Constante `llama-3.2-3b` | 0,4578 | la que se usó hasta ahora |
| **Constante `qwen2.5-3b`** | **0,5645** | **la que debería haberse usado** |
| Azar top-2 (200 repeticiones) | 0,4926 | σ = 0,0125 |
| Oráculo | 0,6154 | |
| `utility_matching` | — | cota: entre 0,2860 y 0,6154 |

## El hallazgo: **la línea base estaba mal elegida**

```text
margen del oráculo sobre `llama-3.2-3b`   =  0,1576
margen del oráculo sobre `qwen2.5-3b`     =  0,0509     ← el que de verdad existe
```

El ADR 0029 publicó un margen de **+0,1240** entre el router y la constante. Ese número se midió
contra `llama-3.2-3b`, que era la mejor célula **con el juez viejo**. Con un juez honesto, la mejor
célula es `qwen2.5-3b` y **el margen que cualquier router puede capturar cae a 0,0509, un 68 % menos**.

Esto es el mismo error que el ADR 0029 señaló en los ADR anteriores —comparar contra la alternativa
más barata en vez de la mejor— repetido un nivel más arriba. Y no lo causó el juez: lo causó que la
línea base se eligió con un juez sesgado y nunca se volvió a comprobar.

## Un detalle numérico que hay que señalar

```text
azar_top2 = 0,4926
```

Es **exactamente** el número que el ADR 0029 publicó para `utility_matching` con el juez viejo
(0,4926). **Es una coincidencia**, y se deja escrita precisamente para que nadie la lea como
continuidad: son dos cantidades calculadas con jueces distintos sobre respuestas distintas-misma-
generación, y coincidir en tres decimales no significa nada.

## El azar top-2 ya bate a la constante antigua

```text
azar_top2        = 0,4926
constante llama  = 0,4578
```

Elegir **dos células al azar y quedarse con la mejor de las dos** supera a usar siempre
`llama-3.2-3b`. Es decir: el valor de `llama-3.2-3b` como elección por omisión viene del juez viejo,
no de la célula.

## La cota de `utility_matching` no decide nada

Cualquier nota entre **0,2860** y **0,6154** es compatible con estas 840 respuestas. Ese intervalo es
tan ancho que no permite ni confirmar ni desmentir el 0,4926 publicado. **No se da por bueno ni por
malo**: se declara no medido, y la condición para medirlo es exportar el vector de selección del
router a un artefacto, que es trabajo del próximo prompt.

## Intervalo de confianza

**No se publica un intervalo de confianza para la diferencia router-vs-constante con el juez nuevo**,
porque no hay dos series que comparar: falta la del router. Publicar el IC del cálculo viejo
(`[+0,0496, +0,1504]`, p = 0,0001) con el juez nuevo sería presentar como nuevo un número que no se
ha vuelto a calcular.

Lo que sí se puede afirmar con lo medido: el margen **máximo** que cualquier router podría capturar
sobre la mejor constante es **0,0509**, y el intervalo viejo tenía su extremo inferior en **+0,0496**.
Que el margen disponible (0,0509) sea casi igual al extremo inferior del intervalo que se publicó
como significativo es, en sí, el resultado más incómodo de este ticket.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-judge-rescore.py
.venv/Scripts/python.exe scripts/measure-policy-rescore.py
```
