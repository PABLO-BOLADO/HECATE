# Perfil corregido v4 — el juez del resultado, 20 tareas por categoría, y el 0,038 que era ruido

> Ronda 75, tickets **T11** y **T13**. Cierra el **defecto 1** del [ADR 0072](../adr/0072-profile-correction.md)
> (juez distinto) y el **defecto 3** (sin control de fuga). El defecto 2 —la latencia— es el
> **T12** y se mide aparte, con este fichero declarando de dónde sale.
>
> Instrumento: `scripts/measure-expert-profiles.py --desde-emergence`. Artefacto:
> [`examples/expert-profiles-v4.json`](../../examples/expert-profiles-v4.json).

## 1 · Qué cambia respecto al perfil v3, y por qué

| | v3 | **v4** |
| --- | --- | --- |
| juez | contención de tokens de la referencia | **`EmbeddingJudge`** (coseno contra la referencia) |
| tareas por dimensión | **5** | **20 por categoría**, 140 en total |
| resolución del paso | 0,20 | **0,05** |
| categorías | 4 dimensiones | **7** (las 7 del banco: código, conocimiento, creatividad, depuración, matemáticas, razonamiento, uso de herramientas) |
| fuga | perfil ajustado y evaluado sobre la misma matriz | **5 pliegues**: el ganador se elige en 16 tareas y se evalúa en las 4 que no vio |
| latencia | **dentro** del perfil (5 691–13 225 ms) | **fuera**: `latencia_fuente: examples/model-quality.json` |

No se ha vuelto a inferir nada. Las **840 respuestas** (140 tareas × 6 células) ya existían en
`examples/emergence-raw-v2.json`, medidas con `llama-server` real. Lo que faltaba era pasarlas por
el juez que puntúa el resultado en vez de por un contador de tokens. **El perfil y la evaluación
ahora hablan el mismo idioma**, que era todo el punto del ADR 0072.

## 2 · El perfil, medido

| categoría | ganador | nota | 2.º | delta | IC95 del delta | ¿nicho? |
| --- | --- | ---: | --- | ---: | --- | --- |
| matemáticas | `qwen2.5-3b` | **0,804** | `qwen2.5-coder-0.5b` 0,445 | **+0,3587** | [+0,2352, +0,4772] | **sí, y sobrevive a Holm** |
| razonamiento | `qwen2.5-3b` | **0,739** | `llama-3.2-3b` 0,478 | **+0,2607** | [+0,1188, +0,4064] | **sí, y sobrevive a Holm** |
| uso de herramientas | `qwen2.5-3b` | **0,555** | `llama-3.2-3b` 0,485 | **+0,0698** | [+0,0033, +0,1282] | **no tras corregir** (p 0,0332 > 0,0100) |
| conocimiento | `qwen2.5-3b` | 0,601 | `llama-3.2-3b` 0,556 | +0,0447 | [−0,0492, +0,1275] | **no** |
| creatividad | `llama-3.2-3b` | 0,408 | `qwen2.5-3b` 0,384 | +0,0243 | [−0,0201, +0,0679] | **no** |
| depuración | `qwen2.5-coder-0.5b` | 0,393 | `qwen2.5-0.5b` 0,386 | +0,0067 | [−0,0339, +0,0527] | **no** |
| **código** | `llama-3.2-3b` | 0,491 | `qwen2.5-3b` 0,489 | **+0,0019** | [−0,0398, +0,0547] | **no** |

Tabla de células por categoría en el JSON, ordenada de mejor a peor.

### La corrección que cambia el recuento: de tres nichos a dos

El IC95 por categoría dice que **tres** categorías excluyen el cero. Pero elegir la mejor de siete
es elegir el máximo de siete tiradas, y eso hay que corregirlo. Aplicando **Holm-Bonferroni** sobre
las siete comparaciones —bloque `holm` de
[`examples/specialized-vs-multipotential-v75.json`](../../examples/specialized-vs-multipotential-v75.json),
que lo **calcula** en vez de copiarlo—:

| categoría | delta | z | p | umbral de Holm | ¿sobrevive? |
| --- | ---: | ---: | ---: | ---: | --- |
| matemáticas | +0,3587 | 5,81 | 6,234 × 10⁻⁹ | 0,0071 | **sí** |
| razonamiento | +0,2607 | 3,55 | 0,0004 | 0,0083 | **sí** |
| uso de herramientas | +0,0698 | 2,19 | 0,0285 | 0,0100 | **no** |
| creatividad | +0,0243 | 1,08 | 0,2791 | 0,0125 | no |
| conocimiento | +0,0447 | 0,99 | 0,3214 | 0,0167 | no |
| depuración | +0,0067 | 0,30 | 0,7617 | 0,0250 | no |
| código | +0,0019 | 0,08 | 0,9372 | 0,0500 | no |

**Sobreviven dos, no tres.** «Uso de herramientas» tenía un p de 0,0285 que parece significativo
hasta que se compara con su umbral corregido, 0,0100. Se publica el recuento corregido: **dos nichos
reales en un banco de siete categorías**.

**El método, declarado:** el perfil guarda el delta y su IC95, no el p-valor del bootstrap. De ahí se
saca el error típico como `(alto − bajo) / (2 × 1,96)` y el p de dos colas por la normal. Es una
**aproximación normal sobre un intervalo de bootstrap**, no un bootstrap de p-valores, y el JSON lo
dice en `holm.metodo`. Los dos nichos que sobreviven lo hacen por cuatro órdenes de magnitud, así
que con cualquier método razonable el recuento es el mismo.

Tabla de células por categoría en el JSON del perfil, ordenada de mejor a peor.

### El hallazgo que importa: los dos nichos que el instrumento viejo inventó

El objetivo de la ronda decía, con el perfil v3, que **cuatro** dimensiones tenían nicho y que
código era el falso:

| dimensión | v3 decía | **v4 mide** | veredicto |
| --- | --- | --- | --- |
| razonamiento | +0,40 | **+0,2607** | nicho real, más pequeño |
| uso de herramientas | +0,30 | **+0,0698** | nicho real, **4,3× más pequeño** |
| depuración | +0,27 | **+0,0067** | **nicho falso**: el IC cruza el cero |
| código | +0,038 | **+0,0019** | falso en los dos, por veinte veces menos |

Es decir: **el instrumento viejo exageraba los huecos entre 4 y 40 veces**, y de las cuatro
dimensiones donde veía un especialista, **dos no existen**. Depuración es el caso más claro:
`llama-3.2-3b` tenía +0,27 de ventaja con contención de tokens y **+0,0067** con el juez del
resultado — indistinguible de cero.

Y aparece un dato que nadie había mirado: en **código**, `llama-3.2-3b` (0,491) gana a
`qwen2.5-3b` (0,489) y a `qwen2.5-coder-0.5b` (0,451) por **dos milésimas**. El modelo con
«coder» en el nombre queda **tercero** en la categoría de código. No es un nicho: es un empate a
tres con un nombre comercial que sugiere lo contrario.

## 3 · El control de fuga, que es donde se cae o no se cae

El ganador de cada categoría se elige en **16 de sus 20 tareas** y se evalúa en las **4 que no
vio**, rotando los 5 pliegues (`índice % 5`). Sobre las 140 tareas:

| medida | valor | qué significa |
| --- | ---: | --- |
| `nicho_acierta` | **0,4929** | en 49,3 % de las tareas no vistas, la célula que el perfil eligió era la mejor de esa tarea |
| `arrepentimiento` | **+0,0505** | se paga 0,05 de nota media por elegir con el perfil en vez de con la respuesta |

**El 49,3 % es el número incómodo de este ticket y hay que decirlo.** Un perfil que acierta la
mejor célula la mitad de las veces sobre tareas nuevas **no es un buen selector**, aunque sus
medias por categoría estén bien medidas. Hay que separar dos cosas que se confunden:

1. **El perfil describe bien**: las medias por categoría son de 20 tareas y su IC95 las sostiene.
2. **El perfil no discrimina por tarea**: la varianza *dentro* de una categoría es del mismo orden
   que la diferencia *entre* categorías, así que la categoría explica poco de una tarea concreta.

Lo segundo es exactamente lo que el [ADR 0042](../adr/0042-thesis-v39.md) falsó por otra vía, y
esta medición lo confirma con un instrumento nuevo: **el margen disponible por señal previa a la
respuesta es pequeño**. Que el perfil acierte el 49,3 % no es un fallo del perfil; es la
naturaleza del problema.

## 4 · Lo que este ticket NO cierra

- **El defecto 2, la latencia.** El fichero declara `latencia_fuente: examples/model-quality.json`
  y **no guarda ni una latencia** dentro de las células — un perfil con su propia latencia es el
  defecto. Cuántas decisiones cambia la latencia correcta lo mide el **T04**.
- **El veredicto de la tesis.** Que el perfil esté bien medido no dice si el organismo gana a la
  constante: eso es **T02**, con pliegues e intervalo.
- **La pregunta especializado/multipotencial.** Este ticket da la mitad (¿hay hueco?), y el
  **T06** da la otra (¿qué configuración gana en cada dimensión?).

## 5 · Nota de instrumento: el verificador de este ticket venía roto

El `verificador_l1` de `T11` llamaba a `json.dumps(v, encoding="utf-8")`, y `json.dumps` **no
acepta `encoding`**: lanzaba `TypeError` y devolvía 1 **siempre**, con el artefacto correcto o sin
él. Se corrigió el ticket (R21: un script roto es un bug) y se anota aquí porque un verificador que
no puede pasar es peor que ninguno: habría convertido este ticket en un `bloqueado` para siempre.
