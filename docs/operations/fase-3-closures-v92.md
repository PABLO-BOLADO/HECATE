# Fase 3 · cierre · el extremo a extremo con tareas reales

> **Ronda 92** · tickets **T27–T34** · 8 tickets · real ≈ 1,5 h
> Fase 2 publicada en `21ccb0c` · **40 generaciones**, el presupuesto declarado

## 1 · Lo que se midió, y contra qué

El binario, no el arnés. `scripts/measure-binario-v92.py` arranca `hecate-node serve` y le habla por
HTTP a `/v1/completions`, que es la misma puerta que usa un cliente. Motor:
`qwen2.5-coder-1.5b-instruct-q4_k_m.gguf`. Tope 96 tokens.

Veinte tareas elegidas **por el `sha256` de su identificador**, selladas antes de medir (R72) y
repartidas por turnos entre las siete categorías del banco: 3·3·2·3·3·3·3. La selección se puede
recalcular desde el banco con `--seco`.

## 2 · El resultado

| | con instrucción | sin instrucción |
| --- | ---: | ---: |
| tokens · media | **31,3** | **95,6** |
| tokens · mediana | 11,5 | 96,0 |
| tokens · rango | 2 – 96 | 88 – 96 |
| tareas ≤ 20 tokens | **11 / 20** | **0 / 20** |
| tareas en el tope (≥ 90) | 3 / 20 | **19 / 20** |
| latencia media | **1 810 ms** | **5 495 ms** |
| palabras medias | 19,8 | 52,5 |
| cumplen el formato | **11 / 20 = 55 %** | **0 / 20 = 0 %** |

**El cociente es 3,05× en tokens y 3,04× en latencia.** Y el cumplimiento pasa de cero a once.

Lo que el segundo brazo hace, y que ninguna media captura: repite frases. `La ballena es mamífero.`
×6 · `Por favor, no incluyas el otoño` ×6 · `El poema debe tener una estructura` ×3 · y continúa las
secuencias numéricas en bucle — `48 96 192 384 768 1536 3072 6144`, `16 32 64 128 256 512 1024 2048`.
Eso es un endpoint de continuación haciendo continuación, exactamente como la fase 1 predijo.

Con instrucción, la misma tarea contesta `48` y `16`. Y `1024`, `4`, `42`, `75`, `1789`, `225`.

## 3 · P1 · **falsada**

> *Predicción:* el binario con la instrucción baja de **62,12 a ≤ 20** tokens/tarea.
> *Falsación:* `> 30` → la instrucción no gobierna el motor y la palanca no existe.

**Medido: 31,3. Falsada por 1,3 tokens.**

La predicción se cumple en la dirección y falla en la magnitud. Tres tareas —`c08`, `c09`, `d01`, las
tres del tipo «explica cómo…»— siguen llegando al tope de 96 aunque el modelo ya sepa que le toca
responder: el problema deja de ser *que no contesta* y pasa a ser *que se enrolla*. Suman **288 de
los 626 tokens**, el **46 % de la media**, con tres tareas de veinte.

Las otras diecisiete dan 19,9, y **ese número no rescata la predicción**: es la media de las tareas
que ya se habían quedado cortas, y quitar las tres largas después de ver el resultado es elegir el
denominador después del numerador. Se publica para saber dónde está el problema, no para mover el
veredicto.

**El matiz del tope, y por qué se publica.** El 62,12 de la ronda 91 se midió con el tope del
producto (64) y era el **97 % de ese tope**. Aquí se midió con 96 a propósito (§6 del presupuesto):
si el defecto estuviera en el tope, un tope mayor lo delataría. Con el tope del producto, las tres
tareas de 96 se truncarían a 64 y la media daría **25,4** — por debajo de 30, o sea `indeterminada`
en vez de `falsada`. **Las dos lecturas incumplen el «≤ 20»**, y se publican las dos porque el
veredicto depende del tope y elegir el tope después de ver el número es el mismo defecto por el otro
lado.

No se re-mide para que salga mejor (R14). El umbral no se mueve (R38).

## 4 · P2 · **falsada**

> *Predicción:* el cumplimiento del formato en el binario es **≥ 85 %**.
> *Falsación:* `< 70 %` → el motor ignora la instrucción y R149 no se puede cumplir.

**Medido: 55 %. Falsada por 15 puntos.**

El criterio se declaró **antes** de medir: no vacía · **≤ 12 palabras** · no repite una frase más de
dos veces · no repite el enunciado. Las nueve que no cumplen lo hacen todas por el mismo motivo: más
de 12 palabras. Ninguna repite frases, ninguna repite el enunciado. Es decir: **el motor ya no está
ignorando la instrucción** —el criterio que detecta eso da 0 % en el otro brazo y 0 casos aquí— pero
no es tan breve como el criterio de 12 palabras exige.

**El criterio era más estricto que la instrucción.** «Responde de forma breve y directa» no dice
doce palabras; dice breve. `h18` contestó en 19 palabras con una definición de *hash* completa y
correcta. Se publica como lo que es: el criterio de 12 palabras **no medía lo que la instrucción
pide**, y aun así **no se cambia después de ver el número**. Queda anotado como deuda para que la
fase 7 lo declare antes de medir, no después.

## 5 · Lo que sí queda demostrado

Ninguna de las dos predicciones se cumple, y sin embargo el defecto está arreglado. La diferencia
entre las dos cosas es la que importa:

| lo que se quería arreglar | antes | después | ¿arreglado? |
| --- | ---: | ---: | --- |
| el modelo no recibe la orden de responder | 0/20 cumplen | 11/20 cumplen | **sí** |
| el binario escribe hasta el tope | 19/20 en el tope | 3/20 en el tope | **sí, en 17 de 20** |
| la latencia la paga el bucle | 5 495 ms | 1 810 ms | **sí, 3,04×** |

Lo que **no** está demostrado es que la respuesta sea lo bastante breve para el umbral que se
escribió. Eso es un problema distinto, más pequeño, y se arregla con una instrucción más estricta o
con un `max_tokens` menor — no con la plantilla de chat, que ya está puesta.

## 6 · La palanca **no se cobra**

`verbosidad_instruccion_sistema` sigue con **`puntos_cobrados: 0.0`**.

Cobrar 4,115 puntos exigiría que P1 se cumpliera, y P1 se falsó. El cableado está hecho y
demostrado; **la ganancia que se prometió con él, no**. R11: si una métrica baja, se publica la
bajada. Aquí lo que se publica es que la mejora es real (3,05×) pero **no alcanza el umbral que la
ronda 91 usó para valorarla en 4,115 puntos**.

Cobrar los puntos con la media en 31,3 sería el defecto de siempre: un número que sube porque el
instrumento cambió de opinión.

## 7 · Lo que la fase deja anotado

- **Tres tareas se enrollan** (`c08`, `c09`, `d01`): son las del tipo «explica cómo». Una instrucción
  que además fije la longitud —«como máximo dos frases»— es el candidato natural para bajarlas, y
  **hay que declarar el criterio antes de medir**. Va a la fase 7.
- **El criterio de 12 palabras no medía «breve».** Se declara en la fase 7 antes de medir.
- **La latencia de 1 810 ms no es comparable con la de `latencia-v91.json`** (0,1342 en unidades
  normalizadas): aquella se midió por el arnés con otro protocolo. La comparación válida es la de
  esta misma sesión, 5 495 → 1 810. La latencia del producto según la fórmula es la fase 4.
- **`prompt_tokens` no se apuntó.** El adaptador de chat no pide `usage` al servidor, así que el
  coste en entrada —los ~43 tokens de plantilla que la fase 1 estimó— **sigue sin medir en el
  binario**. Deuda con nombre para la fase 4.

## 8 · Verificación

```bash
.venv/Scripts/python.exe scripts/measure-binario-v92.py --seco   # 0 generaciones, el sello
.venv/Scripts/python.exe scripts/measure-binario-v92.py          # las 40
.venv/Scripts/python.exe scripts/analiza-binario-v92.py          # P1 y P2
```

Artefactos: `examples/binario-v92.json` (40 generaciones) · `examples/binario-analisis-v92.json`
(el contraste) · `docs/operations/presupuesto-generacion-v92.md` (el presupuesto, ejecutado).

Cifras al cerrar la fase: 132 pasos · **800** documentos · 187 ADR · 1 420 tests de Rust · 927 de
Python.
