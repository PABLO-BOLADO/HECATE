# El cuello del eje capacidad · T47

> **Qué decide este documento.** Por qué el eje de capacidad da 0,4444 y 0,5714 en vez de acercarse a
> 1, y cuál de los cuatro candidatos —bus, pool, juez, banco— es el que lo limita. Con la cifra de la
> fase 3 delante, no con una hipótesis.

## 1 · La cifra, para no perderla de vista

| banco | solo-tejido | solo-router | empate | capacidad | `p` |
| --- | ---: | ---: | ---: | ---: | ---: |
| ciego 1 (80) | **4** | **5** | 37 | **0,4444** | 1,0000 |
| ciego 2 (60) | **8** | **6** | 9 | **0,5714** | 0,7905 |

De 80 tareas, **solo 9 discriminan** en el banco grande. Las otras 71 las resuelven los dos, las fallan
los dos, o no se pueden comparar. **El eje no mide cuánto acierta el tejido: mide dónde acierta y el
router no.**

## 2 · Los cuatro candidatos, descartados con datos

### ¿El banco?

**No.** El banco 1 discrimina en 9 tareas y el banco 2 en 14. Si el problema fuera el banco, el banco 2
daría una cifra distinta por falta de potencia, no por falta de señal. Y la da —0,5714— pero **sin
significación** (`p = 0,7905`). **Un banco no se arregla añadiendo tareas si la regla no compone.**

### ¿El bus?

**No en este eje.** La coherencia mide el aprovechamiento del bus y da 0,3750, peor que el azar. Eso
significa que el bus **funciona** —se consulta— y que se desperdicia. Si el bus no funcionara, las dos
arquitecturas serían la misma y no habría 9 tareas discriminantes.

### ¿El juez?

**Parcialmente.** El juez de tres componentes (corrección 40 %, razonamiento 40 %, calibración 20 %)
puntúa cada respuesta contra una referencia, y **no distingue una respuesta correcta de una respuesta
consensuada**. Cuando las tres células coinciden en un error, la consistencia lo refuerza. Pero el juez
solo interviene **después** de elegir: no es el que elige.

### ¿El pool?

**Este es el que manda, y se demuestra en el ADR del ataque.**

## 3 · La causa concreta, medida

El pool tiene **7 células** y **2 `Specialist` con nicho declarado**:

| Specialist | nichos | nota |
| --- | --- | ---: |
| `llama-3.2-3b` | `codigo`, `matematicas` | 0,727 |
| `qwen2.5-3b` | `conocimiento` | 0,6404 |

Y las tres células de mejor nota del pool son **`llama-3.2-3b` (0,727), `qwen2.5-coder-1.5b` (0,6419),
`qwen2.5-3b` (0,6404)**.

**El especialista de `codigo` y `matematicas` es también la célula de mejor nota global.** Eso significa
que *componer por nicho* y *seguir al router* son **la misma regla** en 3 de las 7 categorías. La
ventaja por **suma** no tiene de dónde salir: el tejido no contiene nada que no contenga ya la mejor
célula en esas categorías.

**Y en las otras 4 categorías —`creatividad`, `depuracion`, `razonamiento`, `uso_herramientas`— el pool
no tiene ningún `Specialist`**, así que tampoco hay nicho al que preguntar.

## 4 · El cuello, en una frase

> **El pool tiene dos `Specialist`, y los dos son la célula de mejor nota global. Componer por nicho es
> copiar al router, porque el nicho y el global coinciden.**

No es un problema de altitud del banco, ni del bus, ni del juez. Es que **el pool no está
especializado**: tiene células buenas en todo y ninguna buena en algo que las demás no cubran.

## 5 · Qué se hace con esto

| ataque | qué ataca | resultado medido | dónde |
| --- | --- | --- | --- |
| composición por nicho | el cuello descrito arriba | **`artefacto`**: degenera en el router (`solo_router = 0`) | [`composicion-nicho-v82.md`](../benchmarks/composicion-nicho-v82.md) |
| cascada adaptativa | el coste del consenso | **`fragil`**: −55 % de tokens y −2 aciertos en un banco | [`cascada-v82.md`](../benchmarks/cascada-v82.md) |

**Los dos ataques se midieron y ninguno sube el eje.** Eso es un resultado, no un fracaso: dice que el
camino no es reordenar la coordinación, es **cambiar el pool**.

## 6 · Lo que este diagnóstico no hace

- **No promete que un `Specialist` nuevo arregle el eje.** Lo que dice es que sin uno que gane en un
  nicho donde no gane el resto, la ventaja por suma **no puede** manifestarse.
- **No propone tocar el juez.** El juez no elige; elige la regla de agregación.
- **No cierra la línea.** R82: un cuello con nombre y precio.

## 7 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-composicion-v82.py   # el ataque por nicho
.venv/Scripts/python.exe scripts/measure-cascada-v82.py       # el ataque por coste
.venv/Scripts/python.exe scripts/measure-ejes-v82.py          # las cifras del eje
```
