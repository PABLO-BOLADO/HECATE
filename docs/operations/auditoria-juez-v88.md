# Auditoría del juez · la etiqueta la pone una persona

> Ronda 88, fase 4 (T43–T50). **R120**, **R125** ([ADR 0156](../adr/0156-human-label.md)).
>
> El instrumento está construido y probado. **La etiqueta humana no existe todavía**, y este
> documento es el que lo dice sin rodeos.

## El estado, hoy

| pieza | estado | comando |
| --- | --- | --- |
| hoja ciega con 21 respuestas | **construida** | `scripts/build-hoja-ciega-v88.py` |
| plantilla de etiquetas | **construida** | `scripts/auditar-juez.py --plantilla` |
| ingestor con matriz 3×3, `p_o`, `p_e` y κ | **construido y probado** | `scripts/auditar-juez.py --etiquetas <f>` |
| **las 21 etiquetas humanas** | **NO existen** | las pone el titular, ~15 min |

`T46` queda **`propuesta_con_ADR`**. No se autorrellena: sería la etiqueta la poniendo el sistema,
que es exactamente lo que R125 prohíbe.

## Las tres condiciones del protocolo

### 1 · A ciegas

La hoja **no lleva la nota del juez**. Ni la columna, ni el número, ni el veredicto. `check-rules.py
--solo-etiqueta-humana` falla si aparece cualquiera de `nota_juez`, `nota`, `score_juez`,
`veredicto_juez` en una entrada.

**Por qué:** con la nota a la vista, quien etiqueta tiende a confirmarla, y la auditoría empieza a
medir **acuerdo con el juez** en vez de **corrección**. Es el defecto que R120 cierra, con otra ropa.

Y la nota del juez tampoco se calcula antes: la hoja se construye desde el volcado crudo, y el
ingestor recalcula la nota **después** de leer la etiqueta.

### 2 · Corrección, no coincidencia

La hoja pide `correcta` / `parcial` / `incorrecta` sobre la **respuesta**, no sobre si uno está de
acuerdo con el juez. La instrucción escrita en el fichero es literal:

> Para cada respuesta, marca una de: `correcta`, `parcial`, `incorrecta`. Mira SOLO el enunciado y
> la respuesta. No hay nota del juez que consultar, y eso es deliberado.

### 3 · Sorteo con semilla declarada

`semilla: 88`, 3 respuestas por categoría, 7 categorías → **21**.

La célula también se sortea entre las que contestaron esa tarea. Si se mostrara siempre la de más
confianza, la hoja estaría sesgada hacia las respuestas buenas y el κ saldría alto **por
construcción**.

Cualquiera reconstruye la hoja y comprueba que no se eligieron las respuestas que al juez le
convenían:

```bash
.venv/Scripts/python.exe scripts/build-hoja-ciega-v88.py        # reconstruye
.venv/Scripts/python.exe scripts/build-hoja-ciega-v88.py --verificar
```

## Los tres números, y por qué κ sola no basta

κ = (p_o − p_e) / (1 − p_e). Con 21 respuestas y tres clases, `p_e` sale alto por azar: dos
etiquetadores que reparten al azar ya coinciden ~33 % de las veces.

| cifra | qué dice |
| --- | --- |
| **acuerdo observado** `p_o` | cuántas veces coincidieron, sin corregir |
| **acuerdo esperado** `p_e` | cuánto coincidirían por azar dadas sus distribuciones |
| **κ** | lo que queda por encima del azar |

Publicar solo κ esconde el caso en que `p_o` y `p_e` son los dos altos y κ sale bajo por aritmética,
no porque el juez falle.

### La aritmética, verificada

El ingestor se probó con tres matrices de control (no con etiquetas del juez):

| matriz | `p_o` | `p_e` | κ |
| --- | ---: | ---: | ---: |
| acuerdo alto | 0,8095 | 0,3651 | **0,7000** |
| diagonal perfecta | 1,0000 | 0,3333 | **1,0000** |
| sin acuerdo | 0,0000 | 0,3333 | **−0,5000** |

Los tres casos son los que tienen que dar y dan.

## La regla de decisión, escrita antes de ver el número

| κ | consecuencia |
| --- | --- |
| **≥ 0,40** | el juez **sirve** para decidir capacidad |
| **< 0,40** | **no sirve**; se declara cuello con nombre y la capacidad medida con él es **indicativa** |

El 0,40 es el suelo de «acuerdo moderado» de Landis y Koch, está en el ADR 0156 y **no se mueve**
después de ver el resultado.

## Lo que falta, con su comando

```bash
# 1 · la hoja ya está; se entrega a una persona
# 2 · la persona rellena `etiqueta` en examples/juez-etiquetas-v88.json  (~15 min)
# 3 · se calcula la auditoría
.venv/Scripts/python.exe scripts/auditar-juez.py --etiquetas examples/juez-etiquetas-v88.json
```

**Criterio de cierre de T46:** `examples/juez-etiquetas-v88.json` con las 21 etiquetas rellenas,
`quien_etiqueta` con un nombre y `fecha` con la fecha.

**Mientras no exista, el hueco sigue declarado.** No es un fallo del proceso: es el proceso
funcionando. Un agente que se etiquetara a sí mismo a ciegas produciría un κ que no mide nada.

## El estado del juez, que no ha cambiado

`juez-auditoria-v87.json` sigue diciendo lo que decía. **No se reescribe**: es un documento fechado.
La ronda 88 añade `juez-auditoria-v88.json` al lado cuando existan las etiquetas, y el viejo se
marcará `superado_por`.

La consecuencia práctica hoy: **toda cifra de capacidad de esta ronda es indicativa**, porque el
juez que la produce no ha pasado una auditoría humana externa. Se dice en el ADR 0159.
