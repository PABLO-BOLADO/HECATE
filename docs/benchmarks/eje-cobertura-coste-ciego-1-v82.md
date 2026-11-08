# Eje cobertura/coste · banco ciego 1 · Cobertura/coste

> **T34.** Medido con `scripts/measure-ejes-v82.py` sobre las respuestas ya volcadas, **sin
> llamar a ningun modelo**. El banco esta sellado con
> `a64c19bf7e6bce694f3807e32d3474a627495d62425602dde576777b3f999045` y **no se toca**.

## 1 · Que mide

Tareas resueltas por 1 000 tokens, con el denominador declarado antes de medir.

$$\text{cobertura} = \min\!\left(1,\ \frac{\text{tareas tejido}/1000\,\text{tok}}{\text{tareas router}/1000\,\text{tok}}\right)$$

## 2 · La cifra

| campo del eje | valor |
| --- | ---: |
| `tokens_tejido` | 7461 |
| `tokens_router` | 3214 |
| `cobertura_tejido` | 5.495241924674977 |
| `cobertura_router` | 13.067828251400124 |

| contexto del banco | valor |
| --- | ---: |
| `tareas` | 80 |
| `resueltas_tejido` | 41 |
| `resueltas_router` | 42 |

**Estado del eje: `0.4205`.**
Tejido **5.4952** tareas/1 000 tok contra router **13.0678**. El cociente es **0.4205**.

## 3 · El control negativo

| | valor |
| --- | --- |
| que se baraja | **tarea** |
| senal real | 0.4205 |
| senal con barajado | 0.0000 |
| desenlace | **`efecto real`** |

El control se corre sobre `ciego-1-v82.json` con semilla 82 y caida minima 0,05, y **puede tumbar
el eje**: si el barajado reprodujera la senal, este documento diria que el eje no manifiesta y su
peso no se sumaria.

## 4 · Nivel y cuello

| | |
| --- | --- |
| nivel | **`no manifiesta`** |
| cuello | la **coordinacion** consulta tres aportaciones y no resuelve mas que una |

> gastar el doble de tokens para el mismo numero de aciertos no es cobertura.

## 5 · Banco

- **fuente**: judge-tasks.json · categorias de indice par, ordenadas
- **tareas**: 80
- **sello**: `a64c19bf7e6bce694f3807e32d3474a627495d62425602dde576777b3f999045`
- **banco**: `examples/ciego-1-v82.json`

## 6 · Como se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
.venv/Scripts/python.exe scripts/check-rules.py --solo-control-negativo
```

## 7 · Lo que este documento no hace

- **No compara este banco con el otro para elegir el bueno.** Los dos se publican, y coinciden.
- **No declara `artefacto`.** R82 lo prohibe y el control lo desmiente.
- **No mueve el umbral.** La cifra es la que es y el nivel se deriva de ella.
