# Eje versatilidad · banco ciego 2 · Versatilidad

> **T41.** Medido con `scripts/measure-ejes-v82.py` sobre las respuestas ya volcadas, **sin
> llamar a ningun modelo**. El banco esta sellado con
> `40b883d4cb853c79977b6eef595a3c2ff2ef28505709f2507eccfd3dbce7346a` y **no se toca**.

## 1 · Que mide

Categorias en las que el tejido gana a la mejor celula, de las 2 exigidas.

$$\text{versatilidad} = \frac{\text{categorias ganadas}}{2}$$

## 2 · La cifra

| campo del eje | valor |
| --- | ---: |


| contexto del banco | valor |
| --- | ---: |
| `tareas` | 60 |
| `resueltas_tejido` | 17 |
| `resueltas_router` | 15 |

**Estado del eje: `0.0000`.**
`categorias_ganadas` = **[]**. Lista vacia: el tejido no gana en ninguna de las categorias del banco.

## 3 · El control negativo

| | valor |
| --- | --- |
| que se baraja | **categoria** |
| senal real | 0.0000 |
| senal con barajado | 0.0000 |
| desenlace | **`fragil`** |

El control se corre sobre `ciego-1-v82.json` con semilla 82 y caida minima 0,05, y **puede tumbar
el eje**: si el barajado reprodujera la senal, este documento diria que el eje no manifiesta y su
peso no se sumaria.

## 4 · Nivel y cuello

| | |
| --- | --- |
| nivel | **`no manifiesta`** |
| cuello | el **pool**: un solo `Specialist` activo |

> sin una segunda celula con nicho distinto no hay nada que repartir.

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
