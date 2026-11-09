# P3 · el contraste: el pool de 2 enciende la calidad y apaga los tokens (T36)

> **Artefacto de T36.** Predicción escrita en el baseline (`prompt90-baseline.md`, commit
> `6bed948`, antes de medir).
>
> Comando: `.venv/Scripts/python.exe scripts/contraste-p3-v90.py`
> Artefacto: `examples/tokens-pool2-v90.json`

## 1 · La hipótesis, tal como se escribió

> **P3.** El pool de 2 baja `tokens_por_tarea` hasta un estado **≥ 0,90** (≤ 16,67 tokens por tarea).

| campo | valor escrito antes de medir |
| --- | --- |
| magnitud | `tokens_por_tarea` = tokens de la respuesta **entregada**, por tarea |
| meta | `META_TOKENS = 15,0` · `estado = min(1, 15/tokens)` |
| predicción | estado **≥ 0,90** |
| criterio de falsación | **< 0,80** |
| valor de partida | 20,21 tokens → estado **0,7423** |

## 2 · Lo que pasó antes de poder medir: la unidad

El §8 del prompt contaba comparar `pool_de_dos.tokens` (61,54/tarea) con los 20,21 de la constante.
**No son la misma magnitud**: una cuenta el gasto de decidir (las dos células, incluidas las
descartadas) y la otra lo que se entrega. La prueba es exacta:

```
2 829 (qwen2.5-3b) + 5 786 (llama-3.2-3b) = 8 615 = pool_de_dos.tokens
suma de las seis células                 = 33 854 = pool_completo.tokens
```

El script **verifica la pareja antes de medir** y aborta si no cuadra, porque medir sobre una pareja
equivocada daría un número con la forma correcta y el contenido de otra cosa.

## 3 · La medición, en la unidad del ítem

| política de entrega | tokens/tarea | estado | nota | calidad | tokens | **neto** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| hoy (`qwen2.5-3b` constante) | 20,21 | 0,7423 | 0,5265 | — | — | — |
| pool de 2 · entregar la ganadora | 37,62 | 0,3987 | 0,6454 | **+0,475** | −1,031 | **−0,555** |
| pool de 2 · la barata si empatan | **30,48** | **0,4921** | 0,6190 | +0,370 | −0,750 | **−0,381** |

## 4 · El veredicto

**P3 FALSADA.** El mejor estado alcanzable es **0,4921**, no 0,90: está **0,4079 por debajo** de la
predicción y **0,3079 por debajo** del criterio de falsación. No es un fallo de potencia: el efecto va
al revés.

## 5 · Por qué la predicción estaba condenada, y se podía saber antes

La ganadora con el juez de tres componentes suele ser `llama-3.2-3b`, que gasta **41,33** tokens por
tarea frente a los **20,21** de la activa. El pool de 2 no puede entregar menos que una de las dos:
entrega **una de ellas**, y elige la mejor, que es la cara.

El único margen está en el empate —cuando las dos aciertan, entregar la barata—, y eso ahorra
**7,14** tokens (37,62 → 30,48), no los 20 que la predicción necesitaba.

**La predicción confundía «consultar dos células cuesta más» con «entregar cuesta menos».** Son
afirmaciones independientes y la segunda es falsa aquí: el pool mejora **qué** se entrega, no **cuánto**
cuesta entregarlo.

## 6 · El número que de verdad decide, y no es el de la predicción

El pool de 2 **sube la calidad 0,475 puntos** y **baja los tokens 0,750**. Neto en los dos ítems:
**−0,381**.

Y falta el tercer ítem que cobra la factura: `latencia_p50`, peso **0,06**, porque consultar dos
células cuesta dos generaciones. Ese se mide en T31/T32 y no se estima. Si la latencia también empeora,
el neto es peor que −0,381; no puede ser mejor.

## 7 · Lo que NO se hace con este resultado

- **No se cambia el peso del ítem.** 0,03 es el que es.
- **No se adopta el pool «porque mejora la calidad»**: mejora un ítem y empeora tres, y el neto está
  calculado.
- **No se descarta el pool para siempre.** Lo que se descarta es *esta* política de entrega. Una que
  decidiera **antes** de generar —y no después de ver las dos respuestas— gastaría menos, y es lo que
  la fase 4 tiene que probar con la consulta adaptativa.
- **No se declara artefacto.** El pool es una idea sensata y la medición dice dónde falla.

## 8 · Contraste con P1 y P2, para leer la ronda entera

| predicción | qué prometía | medido | veredicto |
| --- | --- | ---: | --- |
| **P1** | la nota del banco sube a ≥ 0,62 | 0,5265 | **falsada** (−0,152 pts) |
| **P3** | los tokens bajan a estado ≥ 0,90 | 0,4921 | **falsada** (−0,750 pts) |
| **P2** | la latencia aguanta con el juez nuevo | pendiente (T33) | — |

Dos de las tres predicciones que el enunciado daba por buenas **empeoran** la cifra en los dos ítems
que tocan. Es el dato que la fase 8 tendrá que mirar de frente al decidir la versión.
