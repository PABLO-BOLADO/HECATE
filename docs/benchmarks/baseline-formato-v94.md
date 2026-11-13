# Baseline del formato por categoría · ronda 94 · **escrito antes de medir**

> Tickets T55 y T56 del prompt 94. **R12**: la hipótesis falsable va antes de codificar, con las
> predicciones escritas aquí. **R72**: el banco está sellado; lo que se sella ahora es **la
> predicción**, para que nadie pueda ajustarla al resultado.

## 1 · El contrato que se va a medir

| parámetro | contrato vigente (v94) | contrato nuevo (`razonado_breve`) |
| --- | --- | --- |
| instrucción | `Responde de forma breve y directa.` | `Piensa el problema paso a paso y da la respuesta al final.` |
| bytes de la instrucción | 34 | **58** |
| `sha256_instruccion` | `ee21afed…` | `1951012c…` |
| `max_tokens` | 512 | 512 |
| plantilla | `completion-crudo` | `completion-crudo` |
| **`sha256_conjunto`** | `8e8674e0…` | **`71bd241d…`** |

**La receta del sello está verificada, no supuesta:** aplicada al conjunto del contrato vigente
reproduce exactamente el `8e8674e0…` publicado (`/c/tmp/sello-razonado-breve.py`, `reproduce: True`).
El sello del contrato nuevo sale de la **misma** receta, con los separadores por defecto de
`json.dumps` y no los compactos.

**Un parámetro cambia y solo uno: la instrucción.** `max_tokens` y `plantilla` siguen donde estaban.
Si cambiaran los tres, un resultado distinto no diría cuál de los tres lo causó (R142).

## 2 · El baseline, medido, no recordado

Nota del brazo `con_instruccion` sobre las **140** tareas canónicas (fase 4):

| categoría | n | nota | acierto | tokens medios | p50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `matematicas` | 20 | **0,7122** | 0,90 | 14,2 | 250,6 ms |
| `codigo` | 20 | **0,6465** | 0,40 | 91,3 | 4 270,1 ms |
| `depuracion` | 20 | **0,6415** | 0,40 | 112,0 | 5 294,2 ms |
| `razonamiento` | 20 | **0,4546** | 0,30 | 8,0 | 470,7 ms |
| `conocimiento` | 20 | **0,4475** | 0,15 | 12,8 | 801,7 ms |
| `uso_herramientas` | 20 | **0,4359** | 0,30 | 22,4 | 941,3 ms |
| `creatividad` | 20 | **0,2190** | 0,00 | 15,2 | 899,0 ms |

**Aviso que ha costado caro ya una vez:** el baseline de `codigo` sobre las **140** tareas es
**0,6465**, no el **0,6273** que publicó la ronda 93 sobre un subconjunto de 35. Comparar contra
0,6273 y contra 0,6465 da dos veredictos distintos para el mismo resultado, y el bueno es el de las
140 (es el banco del contrato vigente).

## 3 · Las predicciones, con su banda de falsación (antes de medir)

Se medirán **cuatro** categorías —`codigo`, `matematicas`, `conocimiento` y `creatividad`— con el
formato nuevo. `creatividad` va **sabiendo lo que se sabe** (fase 6): su techo es **0,6000 < 0,70**,
así que **no se espera que acierte**; se mide para comprobar que el formato no empeora el techo, no
para cubrir la categoría.

| id | categoría | predicción (Δ nota) | se falsa si | por qué se predice eso |
| --- | --- | ---: | --- | --- |
| **P6a** | `codigo` | **≥ +0,07** (0,6465 → **≥ 0,7165**) | Δ < +0,07 | pedir el razonamiento explícito ayuda donde el fallo está en el plan, no en el token |
| **P6b** | `matematicas` | **≥ 0,00** (no baja) | Δ < −0,03 | ya acierta 0,90 con respuesta de 14 tokens: no hay a dónde subir y sí a dónde caer |
| **P6c** | `conocimiento` | **≥ +0,05** | Δ < +0,02 | 12,8 tokens es una respuesta **cortada**, no una respuesta breve |
| **P6d** | `creatividad` | **≤ 0,00** (no sube el techo) | techo > 0,6000 | el techo lo pone la referencia, no el formato |

**P6, la del prompt, es P6a.** Las otras tres se registran aquí porque **una predicción que no se
escribe antes no se puede falsar después**, y esta ronda ya ha falsado dos por medir lo que no era.

## 4 · El neto se calcula con la latencia **medida** (T60 y T61)

El formato razonado-breve **compra nota con tokens**, y los tokens se pagan en dos ítems de la
fórmula: `tokens_por_tarea` (peso 0,03) y `latencia_p50` (peso 0,06). El neto se calcula así, y
**cada término sale de una medición, no de una estimación**:

```
neto = Δ(calidad_del_banco) + Δ(acierto_del_banco) + Δ(throughput)
     + Δ(tokens_por_tarea) + Δ(latencia_p50)
```

| término | de dónde sale | cómo se comprueba que es medido |
| --- | --- | --- |
| `calidad_del_banco` | nota media del brazo, peso 0,04 | el artefacto declara `n` y las 20 tareas |
| `acierto_del_banco` | fracción sobre el umbral 0,70, peso 0,02 | ídem |
| `throughput` | **tokens/s medidos**, no una constante | cinco corridas, agregado publicado (R153) |
| `tokens_por_tarea` | media de tokens **del volcado** | ídem |
| `latencia_p50` | **p50 del volcado** | ídem |

**La latencia no se estima desde los tokens.** Un formato que razona puede gastar más tokens y
además más tiempo por token; suponer proporcionalidad es la clase de atajo que la ronda 88 midió y
encontró falsa (Δ mínima detectable **30,4 ms** con un rango del 13,45 %).
**Si el neto sale negativo, se publica negativo y no se cablea** (R14: el formato nuevo sería otro
sistema y habría que declararlo, no esconderlo).

## 5 · El presupuesto

**60 generaciones**: 20 de `codigo` + 20 de `matematicas` + 20 de `conocimiento`. `creatividad` se
puntúa sobre las 20 ya medidas del brazo vigente para comprobar el techo, **sin generar de nuevo** —
generar 20 más de una categoría cuyo techo ya se conoce sería gastar presupuesto en confirmar el
techo del instrumento, no el efecto del formato.

| categoría | generaciones | por qué |
| --- | ---: | --- |
| `codigo` | **20** | es P6a |
| `matematicas` | **20** | control: aquí el formato **no** debe ayudar |
| `conocimiento` | **20** | es donde la respuesta está truncada, no abreviada |
| `creatividad` | **0** | su techo ya está medido y no depende del formato |
| **total** | **60** | |

## 6 · El comando

```bash
.venv/Scripts/python.exe scripts/measure-banco-v94.py \
  --contrato examples/contrato-generacion-v94-razonado.json \
  --brazos razonado_breve --categoria codigo --salida examples/formato-codigo-v94.json
python scripts/check-fase.py 7
```
