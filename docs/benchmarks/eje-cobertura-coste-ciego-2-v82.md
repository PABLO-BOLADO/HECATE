# Eje cobertura/coste · banco ciego 2 · Cobertura/coste

> **T35.** Medido con `scripts/measure-ejes-v82.py` sobre las respuestas ya volcadas, **sin
> llamar a ningun modelo**. El banco esta sellado con
> `40b883d4cb853c79977b6eef595a3c2ff2ef28505709f2507eccfd3dbce7346a` y **no se toca**.

## 1 · Que mide

Tareas resueltas por 1 000 tokens, con el denominador declarado antes de medir.

$$\text{cobertura} = \min\!\left(1,\ \frac{\text{tareas tejido}/1000\,\text{tok}}{\text{tareas router}/1000\,\text{tok}}\right)$$

## 2 · La cifra

| campo del eje | valor |
| --- | ---: |
| `tokens_tejido` | 5598 |
| `tokens_router` | 2572 |
| `cobertura_tejido` | 3.036798856734548 |
| `cobertura_router` | 5.83203732503888 |

| contexto del banco | valor |
| --- | ---: |
| `tareas` | 60 |
| `resueltas_tejido` | 17 |
| `resueltas_router` | 15 |

**Estado del eje: `0.5207`.**
Tejido **3.0368** tareas/1 000 tok contra router **5.8320**. El cociente es **0.5207**.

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
| nivel | **`manifiesta parcial`** |
| cuello | la **coordinacion** consulta tres aportaciones y no resuelve mas que una |

> gastar el doble de tokens para el mismo numero de aciertos no es cobertura.

## 5 · Banco

- **fuente**: judge-tasks.json · categorias de indice impar, ordenadas
- **tareas**: 60
- **sello**: `40b883d4cb853c79977b6eef595a3c2ff2ef28505709f2507eccfd3dbce7346a`
- **banco**: `examples/ciego-2-v82.json`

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
