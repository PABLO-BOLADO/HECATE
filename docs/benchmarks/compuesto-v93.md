# Los bancos compuestos con el contrato nuevo · ronda 93, fase 5

> Ticket T44 del prompt 93. Sustituye como fuente de verdad a
> [`banco-compuesto-v89.md`](banco-compuesto-v89.md) para la pregunta «¿cuánto resuelve el tejido
> con el contrato que el producto ejecuta hoy?». El artefacto de la ronda 89 **no se reescribe**: se
> marca `superado_por` este y se sigue leyendo para lo que sí mide (R123).

## 1 · Qué cambia y qué no

El medidor de la ronda 89 **no generaba nada**: componía las respuestas de las piezas que ya existían
en los volcados de las rondas 78, 79 y 88. Su tope era el `MAX_TOKENS = 96` que el arnés llevaba
escrito en el código.

El contrato cambió en la fase 1 de esta ronda: `max_tokens` **96 → 512** (R154,
[ADR 0199](../adr/0199-contract-three-params.md)). Una tarea compuesta es la **concatenación** de sus
piezas, así que si las piezas cambian, la composición cambia con ellas. **No hay forma de reusar la
respuesta vieja**: hay que volver a preguntar.

| | ronda 89 | ronda 93 |
| --- | --- | --- |
| generaciones | **0** | las 234 de la tabla de §3 |
| tope | 96 (constante del arnés) | **512** (del contrato) |
| instrucción | la del sitio único | la del sitio único, **la misma** |
| celdas | 6 | 6 |
| composición | concatenación de piezas | **idéntica** |
| puntuación | `acierta()` | **idéntica** |

Lo que **no** cambia se ha dejado igual a propósito: el mismo `_compone_respuesta`, la misma
`_confianza_media`, las mismas tres políticas (`seleccion`, `consenso_numerico`,
`verificacion_cruzada`) y el mismo `acierta`. El analizador **importa** esos ayudantes del medidor de
la ronda 89 en vez de reescribirlos: dos definiciones de «componer» serían dos medidas con el mismo
nombre.

## 2 · El problema de presupuesto, y por qué se mide un solo banco

| banco | tareas | piezas | × 6 celdas |
| --- | ---: | ---: | ---: |
| `composite-bank-v78-p1` | 61 | **39** | **234** |
| `composite-bank-v78-val-p1` | 49 | 35 | 210 |
| `banco-ciego-1-v79` | 98 | 49 | 294 |
| `banco-ciego-2-v79` | 98 | 49 | 294 |
| | | **172** | **1 032** |

El presupuesto declarado de la fase 5 es **244** (R157, [ADR 0202](../adr/0202-budget-priority.md)).
**No llega a la cuarta parte de lo que cuesta la frase «los cuatro bancos compuestos con el contrato
nuevo».**

Se mide **el primero**, que no es una elección de conveniencia: es el banco que da la **base** del
ítem (`n_tejido / total` en `compute-capacity.py`) y por tanto el único con el que se puede contestar
P5. Las otras tres cuestan 210 + 294 + 294 y quedan **declaradas con su precio**, no medidas a medias.

Repartir 244 entre cuatro bancos habría dado 61 generaciones por banco: **una pieza y media por
celda**. Un banco a medias no es un banco más pequeño, es una intersección que se cae por debajo del
suelo y una comparación que no distingue el efecto del ruido.

## 3 · Cómo se compone una respuesta sin inventar nada

Para cada tarea compuesta y cada célula: se toman las respuestas de la célula a las piezas, **en el
orden que el banco declara**, y se concatenan. Después se aplica la política de agregación sobre esas
respuestas compuestas **por célula**.

Tres reglas que la ronda 89 dejó escritas y se heredan sin tocar:

1. **Si a una célula le falta una pieza, esa célula no responde la tarea.** La tarea sale de la
   intersección; no se cuenta como fallo suyo.
2. **Una fila con error no es una respuesta.** El volcado de esta ronda escribe el error dentro de la
   fila (`respuesta: ""`, `error: "..."`) y el analizador la **filtra**. Sin ese filtro, un tiempo
   agotado se leería como una respuesta incorrecta y bajaría la nota por un motivo que no es el
   sistema.
3. **La comparación se hace sobre la intersección**, nunca sobre el total del banco.

## 4 · El sello (R72)

El volcado trae dos huellas, las dos recalculables desde el repositorio sin ejecutar el medidor:

- `sha256_encargo`: `sha256` de `{piezas en orden, max_tokens, sha256 de la instrucción}`. Lo escribe
  el medidor **antes** de la primera generación. Si el volcado trae otra, la corrida **empieza de
  cero** en vez de mezclar dos encargos.
- `sha256_recalculable`: `sha256` de la terna `(celda, tarea, respuesta)` ordenada con
  `separators=(",", ":")`. Es el que publica el artefacto. Sin los separadores por defecto, el
  `sha256` no reproduce el valor publicado y entonces cualquiera pudo escribirlo a mano.

## 5 · Las dos cifras de «el tejido resuelve»

Hay dos y no se mezclan:

| cifra | de dónde sale | cuánto vale |
| --- | --- | ---: |
| `tejido_resuelve_publicado` | la **nota del juez** de la ronda 78 | 7 de 61 |
| `verificacion` | `acierta()` sobre respuestas compuestas | 8 de 61 (ronda 89) |

Son **estadísticos distintos**. Comparar 7 con el número nuevo sería comparar un estadístico con otro
y el resultado subiría sin que nada mejorase: es exactamente la lección de la ronda 78. La comparación
que vale —mismo estadístico, mismo código, misma intersección, **solo cambia el contrato**— está en
§6 de los resultados.

## 6 · Los comandos

```bash
.venv/Scripts/python.exe scripts/measure-compuesto-v93.py --seco --celdas smollm2-135m
.venv/Scripts/python.exe scripts/measure-compuesto-v93.py
.venv/Scripts/python.exe scripts/analiza-compuesto-v93.py
```

## 7 · El resultado: menos truncamiento y menos acierto, a la vez

**234 generaciones, 0 errores.** Mismo código, misma función `acierta()`, mismas 61 tareas:

| política | tope 96 (r89) | tope 512 (r93) | Δ |
| --- | ---: | ---: | ---: |
| `seleccion` | 6 | 4 | **−2** |
| `consenso` | 6 | 5 | **−1** |
| `verificacion` | 8 | 6 | **−2** |
| componen | 20 | **23** | +3 |
| truncadas | 21,7 % | **11,1 %** | −10,6 |

El tope de 512 **bajó el truncamiento a la mitad** (182/840 → 26/234) y **subió la composición** de
20 a 23 tareas. Y la verificación **bajó**.

## 8 · Por qué, y qué no se puede concluir

`acierta()` lee la **última cifra** de la respuesta y no cae a contención cuando encuentra números. La
`solucion_esperada` de una tarea compuesta es **texto + número**, y su última cifra es la de la
**última pieza**. Con el contrato nuevo las respuestas son **4,8× más largas** (193,6 → 923,3
caracteres) y terminan más a menudo en una cifra que no es la esperada.

`examples/comparador-longitud-v93.json` mide el comparador con las dos columnas:

| volcado | tareas | `acierta()` | contención | longitud media |
| --- | ---: | ---: | ---: | ---: |
| tope 96 (r89) | 61 | **8** | **0** | 193,6 |
| tope 512 (r93) | 61 | **6** | **0** | **923,3** |

**La contención da 0 en los dos volcados**: la referencia nunca aparece literalmente en una respuesta
natural. Es decir: en este banco `verificacion` mide «la última cifra», no «la tarea compuesta
resuelta», y esa cifra estrecha bajó porque las respuestas son más largas.

- **Se puede concluir:** con el mismo estadístico y el mismo código, el contrato nuevo no sube la base.
- **No se puede concluir:** que el tejido compone peor. El estadístico mide menos de lo que su nombre
  dice, **en los dos volcados por igual**.

