# A/B de políticas: la constante que se usaba era la peor en calidad y en coste

> Ticket 31 del prompt 57. Ocho selecciones, las mismas 840 respuestas, el juez nuevo.

## La tabla

| Política | Nota | Tokens | p50 | p95 |
| --- | ---: | ---: | ---: | ---: |
| Oráculo | **0,6154** | 28,6 | 2188 ms | 13271 ms |
| **Constante `qwen2.5-3b`** | **0,5645** | **20,2** | 2859 ms | 12296 ms |
| Azar top-2 | 0,4801 | 35,7 | 2559 ms | 14519 ms |
| Constante `llama-3.2-3b` | 0,4578 | **41,3** | 4911 ms | 15202 ms |
| Constante `qwen2.5-coder-0.5b` | 0,4109 | 30,7 | 2038 ms | 10937 ms |
| Constante `qwen2.5-0.5b` | 0,4015 | 31,7 | 1972 ms | 8805 ms |
| Constante `smollm2-360m` | 0,3748 | 42,0 | 2876 ms | 11434 ms |
| Constante `smollm2-135m` | 0,2860 | 75,8 | 8834 ms | 10032 ms |

## El hallazgo que cierra el círculo

`qwen2.5-3b` gana a `llama-3.2-3b` en **las tres dimensiones**:

| | `qwen2.5-3b` | `llama-3.2-3b` | Cociente |
| --- | ---: | ---: | ---: |
| Nota | **0,5645** | 0,4578 | **+23,3 %** |
| Tokens | **20,2** | 41,3 | **la mitad** |
| p50 | **2859 ms** | 4911 ms | **1,72× más rápido** |

`llama-3.2-3b` era la línea base de todos los releases desde la v3.6.0. **Producía las respuestas
más largas de las seis células** (41,3 tokens, solo superada por `smollm2-135m`, que no sabe
contestar). Un juez que es `0,55·longitud + 0,45·cobertura` premia exactamente eso: **la longitud**.

Es decir: la constante que se eligió como referencia *fue seleccionada por el defecto que este
prompt viene a corregir*. El sesgo del juez no solo infló el margen del router (ticket 11):
**eligió al rival más débil y más caro como línea base**.

## El oráculo tampoco es gratis

El oráculo gana 0,0509 sobre `qwen2.5-3b` —el margen real del ticket 11— pero gasta **un 42 % más de
tokens** (28,6 frente a 20,2) y su p50 es menor solo porque elige células pequeñas cuando sirven.
Elegir siempre la mejor celda por tarea no es una política: es una cota superior que exige saber la
respuesta de antemano.

## Lo que esta tabla no mide

- **`utility_matching`**: su selección vive en Rust y no está exportada. Se publica su cota
  (0,2860–0,6154) en `policy-confidence-intervals-v2.md`, y **no se rellena el hueco con una
  aproximación**.
- **Los tiempos y los tokens no son del juez nuevo.** Son de la generación original de la v3.6.0, que
  no se ha repetido. Se incluyen porque una política que gana calidad gastando el doble es otra
  decisión, y ocultarlo sería vender media tabla.
- **No es un A/B intercalado en el sentido estricto** —las dos ramas ejecutándose alternadas en la
  misma sesión—, porque no se ha ejecutado ningún modelo. Es un A/B *sobre respuestas ya generadas*.
  Se dice porque el ticket pedía lo primero y esto es lo segundo.

## La conclusión operativa

Si hubiera que elegir **una** célula hoy, con lo medido, la elección no es la que el repositorio
venía usando. Es `qwen2.5-3b`: mejor nota, la mitad de tokens, y más rápida que la anterior.

Eso no es una política de enrutado nueva —es exactamente lo contrario: es **quitar el enrutado y
usar la mejor célula**, que es lo que el ADR 0029 ya sospechaba y ahora tiene un número detrás.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/measure-policies-ab.py
```

Salida completa en `examples/policies-ab-v39.json`.
