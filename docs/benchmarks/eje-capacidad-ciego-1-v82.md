# Eje capacidad · banco ciego 1 · Capacidad

> **T31.** Medido con `scripts/measure-ejes-v82.py` sobre las respuestas ya volcadas, **sin
> llamar a ningun modelo**. El banco esta sellado con
> `a64c19bf7e6bce694f3807e32d3474a627495d62425602dde576777b3f999045` y **no se toca**.

## 1 · Que mide

Tareas que el tejido resuelve y el router **no** resuelve a ningun coste.

$$\text{capacidad} = \frac{\text{solo\_tejido}}{\text{solo\_tejido} + \text{solo\_router}}$$

## 2 · La cifra

| campo del eje | valor |
| --- | ---: |
| `solo_tejido` | 4 |
| `solo_router` | 5 |
| `discordantes` | 9 |

| contexto del banco | valor |
| --- | ---: |
| `tareas` | 80 |
| `resueltas_tejido` | 41 |
| `resueltas_router` | 42 |

**Estado del eje: `0.4444`.**
**4 de 9** tareas discriminantes a favor del tejido, con **`p = 1.0000`**. Ninguno de los dos bancos cruza `p < 0,05`.

## 3 · El control negativo

| | valor |
| --- | --- |
| que se baraja | **tarea** |
| senal real | 0.4444 |
| senal con barajado | 0.0000 |
| desenlace | **`efecto real`** |

El control se corre sobre `ciego-1-v82.json` con semilla 82 y caida minima 0,05, y **puede tumbar
el eje**: si el barajado reprodujera la senal, este documento diria que el eje no manifiesta y su
peso no se sumaria.

## 4 · Nivel y cuello

| | |
| --- | --- |
| nivel | **`no manifiesta`** |
| cuello | el **juez** no distingue acuerdo de correccion |

> un tejido que gana 4 y pierde 5 no ha ganado: ha empatado hacia abajo.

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
