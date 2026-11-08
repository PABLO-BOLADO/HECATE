# Eje coherencia · banco ciego 1 · Coherencia

> **T37.** Medido con `scripts/measure-ejes-v82.py` sobre las respuestas ya volcadas, **sin
> llamar a ningun modelo**. El banco esta sellado con
> `a64c19bf7e6bce694f3807e32d3474a627495d62425602dde576777b3f999045` y **no se toca**.

## 1 · Que mide

De cada aportacion del bus, cuantas se acaban usando.

$$\text{coherencia} = \frac{\text{usadas}}{\text{consultadas}}$$

## 2 · La cifra

| campo del eje | valor |
| --- | ---: |
| `usadas` | 90 |
| `consultadas` | 240 |

| contexto del banco | valor |
| --- | ---: |
| `tareas` | 80 |
| `resueltas_tejido` | 41 |
| `resueltas_router` | 42 |

**Estado del eje: `0.3750`.**
**90 usadas de 240 consultadas**. El campo `consultadas_sobre_disponible` vale 0.5, que era la lectura de R80 en la ronda 81: se publica para que se vea que **es una constante de diseno** y que por eso no puede ser el estado del eje.

## 3 · El control negativo

| | valor |
| --- | --- |
| que se baraja | **uso** |
| senal real | 0.3750 |
| senal con barajado | 0.5208 |
| desenlace | **`efecto real (negativo)`** |

El control se corre sobre `ciego-1-v82.json` con semilla 82 y caida minima 0,05, y **puede tumbar
el eje**: si el barajado reprodujera la senal, este documento diria que el eje no manifiesta y su
peso no se sumaria.

## 4 · Nivel y cuello

| | |
| --- | --- |
| nivel | **`manifiesta`** |
| cuello | ninguno del sistema: el defecto lo senala el control, no el eje |

> un eje que se queda por debajo de su propio barajado es un defecto, no un empate.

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
