# El A/B del bus · intercalado, con interruptor, y con un resultado que no se puede declarar

> **Cifra:** `con_bus` → `sin_bus` → `con_bus` → `sin_bus`, **50 peticiones por variante**,
> overhead **−0,601 ms** frente a Δ mínima **1,623 ms** → **no detectable**.
>
> Fuente: `examples/bus-overhead-v81.json` · `scripts/measure-bus-overhead.py`

## 1 · El diseño

```
bloque 1: con_bus   (25)
bloque 2: sin_bus   (25)
bloque 3: con_bus   (25)
bloque 4: sin_bus   (25)
```

**Intercalado en la misma sesión** (R3, R48). Nunca «sesión con bus» y «sesión sin bus»: entre dos
sesiones la máquina cambia más que lo que el efecto puede mover, y el cambio se atribuye a lo que se
está probando.

**Calentamiento**: 3 peticiones descartadas por bloque.

**Interruptor**: `HECATE_BUS=0`. Mismo binario, misma configuración, una variable de entorno. Si
hubiera dos binarios no habría A/B: habría dos sistemas.

## 2 · El resultado, y lo que se puede y no se puede decir

| | con bus | sin bus |
| --- | ---: | ---: |
| `p50` | 15,049 ms | 15,650 ms |
| `p95` | 23,627 ms | 25,757 ms |
| media | 12,405 ms | 12,843 ms |
| `n` | 50 | 50 |
| overhead | | **−0,601 ms** |
| Δ mínima detectable | | **1,623 ms** |
| **detectable** | | **no** |

### Se puede decir

- El bus **se ejecuta**: 3 capas de 5 con bus, **0 de 5** con `HECATE_BUS=0`.
- El bus **no añade latencia por encima del suelo del instrumento**.
- Su coste teórico —0,307 ms sumando las cinco capas— está **cinco veces** por debajo de ese suelo.

### No se puede decir

- «El bus acelera 0,6 ms». El signo de una diferencia no detectable es ruido, y publicar el signo es
  leer el ruido.
- «El bus es gratis». No medido ≠ cero. Es **indistinguible de cero con este instrumento**.
- «El bus mejora la respuesta». Eso se mide en el eje de capacidad, y allí la cifra es 4 de 16.

## 3 · El control que hace falta para que el A/B signifique algo

Un A/B sin comprobar que las dos ramas **hacen cosas distintas** no prueba nada. Aquí la prueba está
en el mismo artefacto:

```json
"con_bus": { "layers_run": 3, "state_sync": 28, "consensus_loop": 0 },
"sin_bus": { "layers_run": 0, "state_sync": 0,  "consensus_loop": 0 }
```

`state_sync` pasa de **28 a 0** al apagar el bus. Sin esa columna, la diferencia de latencia podría
venir de cualquier cosa; con ella, se sabe que la rama de control **no ejecuta la función**.

## 4 · Por qué el artefacto dice `detectable: false`

El script **se niega a declarar** una diferencia cuando `|overhead| < delta_minima_ms`. Escribe:

```json
"detectable": false,
"lectura": "el overhead esta POR DEBAJO de la delta minima: no se distingue de ruido"
```

Un script que publicara el signo de cualquier resta sería un generador de conclusiones falsas. Este
publica el suelo del instrumento al lado de la cifra, y deja el veredicto donde se puede auditar.

Δ mínima = `2σ / √n` con `σ` la desviación de las 50 corridas por variante.

## 5 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-bus-overhead.py
jq '{overhead_ms, delta_minima_ms, detectable}' examples/bus-overhead-v81.json
```
