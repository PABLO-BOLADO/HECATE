# El formato corto, medido (v91 · T26–T31)

**P1 se cumple. P2 se falsa.** Y las dos cosas a la vez, porque miden cosas distintas: los tokens
bajan a la mitad de lo pedido, y la nota baja **mientras la corrección sube**.

Todo sale de `examples/verbosidad-corto-v91.json` (420 generaciones) y `examples/verbosidad-v91.json`
(puntuación con el juez vigente). Nada escrito a mano.

---

## 1 · T26 · El formato corto, diseñado

**Una sola regla, sin lista de excepciones:**

```
Responde solo con la respuesta final. Sin explicaciones, sin pasos intermedios.
```

**Por qué una sola regla y no una lista.** Se redactaron dos instrucciones más largas —una con
excepciones («si es código, sí puedes...»), otra con formato de ejemplo— y **se descartaron antes de
medir**. El motivo está en R117 aplicado al prompt: **una instrucción con excepciones deja que el
modelo elija la excepción**, y entonces el cumplimiento del formato no mide el formato, mide la
capacidad del modelo de encontrar la escapatoria. Una regla sola se cumple o no se cumple.

La tercera variante (T30) es la otra mitad del diseño:

```
Piensa el problema paso a paso y despues escribe SOLO la respuesta final, sin repetir el razonamiento.
```

## 2 · T27 y T28 · Los tokens: P1 se cumple

| variante | tokens/tarea | frente a la larga |
| --- | ---: | ---: |
| larga | 47,26 | — |
| **corta** | **10,25** | **−78,3 %** |
| corta con razonamiento | 22,36 | −52,7 % |

| | |
| --- | --- |
| **P1 decía** | los tokens bajan de 20,21 a **≤ 14** |
| **criterio de falsación** | `> 16` → el prompt no gobierna la longitud |
| **lo medido** | **10,25** |
| **veredicto** | **CUMPLE**, con margen: 10,25 < 14 |

**Y contra la cifra que de verdad importa** —los 62,12 tokens que el producto escribe medidos en la
fase 1— la caída es de **62,12 → 10,25, un −83,5 %**.

**El 10,25 está por debajo de `META_TOKENS = 15,0`**, así que el ítem de tokens vale **1,0000** con la
variante corta. Y está por encima de la referencia, que mide **3,25 tokens** (T21): el modelo sigue
escribiendo tres veces lo necesario, pero ya está dentro del margen que el ítem premia.

## 3 · T29 · La nota, con sus tres componentes

| variante | tokens | **nota** | **corrección** | **razonamiento** | cumplimiento del formato |
| --- | ---: | ---: | ---: | ---: | ---: |
| larga | 47,26 | **0,4729** | **0,4000** | **0,5458** | 67 % |
| **corta** | **10,25** | **0,3760** | **0,4179** | 0,3341 | **98 %** |
| corta con razonamiento | 22,36 | 0,4237 | **0,4429** | 0,4045 | 92 % |

### 3.1 · P2 se falsa

| | |
| --- | --- |
| **P2 decía** | la nota no baja más de 0,02: `0,5265 → ≥ 0,5065` |
| **criterio de falsación** | `< 0,48` |
| **lo medido** | **0,3760** |
| **veredicto** | **FALSADA** |

### 3.2 · Pero la corrección **sube**

$$\text{corrección: } 0{,}4000 \to 0{,}4179 = \mathbf{+0{,}0179}$$

$$\text{razonamiento: } 0{,}5458 \to 0{,}3341 = \mathbf{-0{,}2117}$$

**La nota baja 0,0969 y la corrección sube 0,0179.** Las dos cosas son ciertas porque la nota es una
media ponderada y **el componente que cae es el de razonamiento, no el de acierto**.

> **Esto es exactamente lo que T25 anunció antes de medir.** El análisis del juez midió que la
> corrección **baja** con los tokens (−0,13) y el razonamiento **sube** (+0,51). Con esa estructura,
> acortar **tiene que** bajar la nota aunque acierte más: el juez cobra el peaje de haber dejado de
> escribir pasos.

**La respuesta corta acierta más que la larga.** No es una opinión: es `0,4179 > 0,4000` medido sobre
las mismas 140 tareas, la misma semilla y el mismo proceso.

### 3.3 · Y la mejor corrección no está en el extremo

$$0{,}4429 \text{ (corta con razonamiento)} > 0{,}4179 \text{ (corta)} > 0{,}4000 \text{ (larga)}$$

**Pedir «piensa y entrega solo la respuesta» da la corrección más alta de las tres**, con 22,36 tokens
en vez de 47,26. Es el hallazgo que la tercera variante de R143.2 existía para encontrar, y sale en la
dirección que nadie había medido: **ni la más larga ni la más corta son las que más aciertan.**

## 4 · T30 · La tercera variante, y lo que separa

| comparación | tokens | corrección | razonamiento | nota |
| --- | ---: | ---: | ---: | ---: |
| larga → corta | −78,3 % | **+0,0179** | **−0,2117** | −0,0969 |
| larga → corta con razonamiento | −52,7 % | **+0,0429** | −0,1413 | −0,0492 |

**Las dos variantes cortas suben la corrección y bajan el razonamiento.** Lo que distingue a la tercera
no es que recupere razonamiento —también lo pierde, porque no lo escribe— sino que **conserva más
acierto con más tokens**. Es la curva, no un escalón.

## 5 · T31 · El neto, con sus tres sumandos

$$\text{neto} = \Delta\text{estado}_{latencia} \times 0{,}06 \times 100 + \Delta\text{estado}_{tokens} \times 0{,}03 \times 100 + \Delta\text{nota} \times 0{,}15$$

| variante | latencia | tokens | nota | **neto** |
| --- | ---: | ---: | ---: | ---: |
| **corta** | **+3,821** | **+2,048** | **−1,453** | **+4,415** |
| corta con razonamiento | +1,178 | +1,060 | −0,738 | **+1,501** |

**Los dos netos son positivos.** La ganancia de latencia y de tokens **supera con creces** lo que cuesta
el componente de razonamiento.

### 5.1 · La sensibilidad al peso de la nota, publicada antes de que la pidan

El peso 0,15 es una decisión declarada, y por eso se publica el neto con cuatro pesos:

| peso de la nota | neto de la variante corta |
| ---: | ---: |
| 0,10 | **+4,900** |
| **0,15** (el declarado) | **+4,415** |
| 0,20 | **+3,931** |
| 0,25 | **+3,447** |

**Positivo en los cuatro.** Si el signo dependiera del peso, no habría conclusión; no depende.

### 5.2 · El estado de la latencia del corto, con la tasa medida

El p50 de cada variante se estima con la tasa **medida en la fase 1** (`171,55 ms/token`), no con la
de la ronda 90 (que era un cociente con 91 tokens, y no extrapola — lo dice `p50-honesto-v91.md` §3):

| variante | tokens | p50 estimado | `estado_latencia` |
| --- | ---: | ---: | ---: |
| larga | 47,26 | 8 107,5 ms | 0,1764 |
| **corta** | **10,25** | **1 758,4 ms** | **0,8132** |
| corta con razonamiento | 22,36 | 3 835,9 ms | 0,3728 |

**La variante corta cruza la meta de 1 430 ms de cerca**: 1 758 ms es un 23 % por encima. No llega a
1,0, pero pasa de 0,18 a 0,81.

**Es una estimación, no una medición.** La latencia del formato corto se **mide** en la fase 3 (T35) con
el protocolo de R139. Aquí se usa para calcular el neto, y se declara que es una estimación.

## 6 · El cumplimiento del formato (T42 adelantado, porque el dato ya está)

| variante | respuestas que respetan la instrucción |
| --- | ---: |
| larga | 67 % (no hay instrucción; se mide con el mismo criterio) |
| **corta** | **98 %** |
| corta con razonamiento | 92 % |

**El 98 % significa que el prompt gobierna**: de 140 respuestas, solo 3 no respetan «solo la respuesta
final». El criterio del prompt era «si más del 20 % la ignoran, el prompt no gobierna y P1 se falsa»;
está en el 2 %.

## 7 · Lo que esto decide, y lo que no

**Decide que la palanca existe y que es grande.** 420 generaciones, tres variantes, mismas tareas,
misma semilla, mismo proceso, intercaladas. La caída de tokens es del 78,3 % y el neto es **+4,415**
puntos con el peso declarado y positivo con cualquier peso razonable.

**No decide que se adopte.** Eso es la fase 3 (T43), y allí hay que resolver dos cosas que aquí solo se
nombran:

1. **El juez premia el razonamiento, y acortar lo quita.** Adoptar el formato corto baja la nota
   **0,0969** sin que la respuesta empeore. Si el objetivo es la corrección, es una mejora con una
   métrica que baja — el caso exacto que la ronda 80 pagó caro.
2. **La variante con razonamiento acierta más** (0,4429) y cuesta menos que la larga (−52,7 % en
   tokens). Es un punto intermedio en la curva, y T37 tiene que decidir **en la curva**, no entre dos.

## 8 · Lo que esta fase NO puede afirmar

- **No afirma que la nota baje por perder calidad.** Baja porque el componente de razonamiento cae
  −0,2117 mientras la corrección sube +0,0179. Publicar «la calidad bajó» sería falso.
- **No afirma la latencia del formato corto.** Es una estimación con la tasa medida; se mide en T35.
- **No adopta.** Fase 3, con la curva completa y la decisión escrita (R146, T43).
- **No re-mide el pool de 2** (R14).

## 9 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-verbosidad-v91.py --seco   # 420 generaciones declaradas
.venv/Scripts/python.exe scripts/measure-verbosidad-v91.py          # ~18 min medidos
.venv/Scripts/python.exe scripts/puntua-verbosidad-v91.py           # nota, componentes y neto
```

**Duración medida: 18 minutos** para las 420 generaciones (de 11:04:32 a 11:23:21).
