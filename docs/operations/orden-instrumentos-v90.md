# El orden de los dos instrumentos sobre las mismas seis políticas (T15)

- **Ronda**: 90 · **Fase**: 1 · **Reglas**: R96, R123, R136

## El cálculo, ejecutado

```bash
.venv/Scripts/python.exe -c "
import json
ab = json.load(open('examples/policies-ab-v39.json'))
v81 = json.load(open('examples/pool-v81.json'))
viejo = {f['politica'].removeprefix('constante_'): f['nota']
         for f in ab['politicas'] if f['politica'].startswith('constante_')}
nuevo = v81['notas_por_celda']
for c in sorted(viejo, key=lambda c: -viejo[c]):
    print(f'{c:24s} {viejo[c]:.4f}  {nuevo[c]:.4f}')
"
```

## Las notas

| célula | con embeddings | con 3 componentes | Δ |
| --- | ---: | ---: | ---: |
| `qwen2.5-3b` | **0,5645** | 0,6404 | +0,0759 |
| `llama-3.2-3b` | 0,4578 | **0,7270** | **+0,2692** |
| `qwen2.5-coder-0.5b` | 0,4109 | 0,5505 | +0,1396 |
| `qwen2.5-0.5b` | 0,4015 | 0,6159 | +0,2144 |
| `smollm2-360m` | 0,3748 | 0,5160 | +0,1412 |
| `smollm2-135m` | 0,2860 | 0,3523 | +0,0663 |

**Las seis suben.** El instrumento vigente no es más severo: es más correcto.

## El orden, que es lo que importa

| puesto | con embeddings | con 3 componentes |
| ---: | --- | --- |
| 1 | `qwen2.5-3b` | **`llama-3.2-3b`** |
| 2 | `llama-3.2-3b` | `qwen2.5-3b` |
| 3 | `qwen2.5-coder-0.5b` | **`qwen2.5-0.5b`** |
| 4 | `qwen2.5-0.5b` | **`qwen2.5-coder-0.5b`** |
| 5 | `smollm2-360m` | `smollm2-360m` |
| 6 | `smollm2-135m` | `smollm2-135m` |

**Cambian el primer puesto y los puestos 3 y 4.** Y el primer puesto es el que decide qué política
corre: el sistema ejecuta `constante_qwen2.5-3b`, elegida porque era primera con el juez viejo.
**Con el instrumento vigente es segunda.**

## Corrección al enunciado, publicada

El §0.3 del prompt dice que `llama-3.2-3b` pasa **«de cuarto a primero»**. **No es cuarto: es segundo.**

| | enunciado | medido |
| --- | --- | --- |
| puesto de `llama-3.2-3b` con embeddings | «cuarto» | **segundo** (0,4578, solo por detrás de 0,5645) |
| puesto con 3 componentes | primero | **primero** (0,7270) |

La conclusión del enunciado —*«el instrumento vigente puntúa más alto y mejor ordenado»*— **se
sostiene igual**, y la que importa para la ronda también: **la política activa está mal elegida**. Pero
el salto es de **2.º a 1.º**, no de 4.º a 1.º, y publicarlo como 4.º sería inflar el efecto de un
instrumento con una cifra que no es.

## Lo que esto NO dice

**No dice que adoptar `llama-3.2-3b` suba la capacidad.** En este repo, `notas_por_celda` **no es** la
fuente de `calidad_del_banco`: el ítem lee `constante_qwen2.5-3b.nota` de `policies-ab-v39.json`,
porque **la política que corre es `qwen2.5-3b`**, no la mejor célula. Cambiar la célula que corre es un
cambio de sistema y va aparte, con su medición.

Es la trampa de la ronda: confundir «la mejor célula puntúa más» con «el ítem sube».

## De dónde salen las notas nuevas

`examples/pool-v81.json` → `notas_por_celda`, medido el 2026-11-08 en la ronda 81 con el juez de tres
componentes. **Es el mismo instrumento que el vigente**, así que su antigüedad no lo invalida: lo que
lo invalida es que la fórmula no lo lee.
