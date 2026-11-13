# ADR 0210 · La nota se paga en longitud: el componente de razonamiento es un proxy de caracteres

- **Estado**: aceptado
- **Fecha**: 2026-11-13
- **Ronda**: 95
- **Reglas**: R165 (nueva), R111 (el juez lee la respuesta completa), R84 (tres componentes),
  R96 (el juez verifica corrección, no acuerdo), R97 (diagnóstico antes de atacar), R121 (un eje
  suma solo si su control lo permite), R125 (la etiqueta humana no la pone el sistema), R145 (una
  regla que no gobierna se ejecuta o se retira), R158 (una conclusión sobre instrumento defectuoso se
  reabre con su precio)
- **Enmienda a**: [ADR 0208](0208-la-nota-se-paga-en-estructura.md) y
  [ADR 0209](0209-el-coste-esta-en-dos-categorias.md) **en su tesis**. La medición de esta fase la
  contradice: **la nota se paga, en buena parte, en caracteres.**

## Contexto

El [ADR 0208](0208-la-nota-se-paga-en-estructura.md) abrió la ronda con la tesis «la nota se paga en
estructura, no en tokens», y el [ADR 0209](0209-el-coste-esta-en-dos-categorias.md) midió que truncar
a la primera frase cuesta **−0,1014** de nota. Faltaba saber **por qué componente** se paga esa nota.
Esta fase lo mide, sin generar nada.

## Decisión

### 1 · La fórmula efectiva, publicada (T17, R165)

| componente | peso declarado (R84) | valor medido | peso efectivo |
| --- | ---: | ---: | ---: |
| `correccion` | 0,4 | **0,6056** | **0,5000** |
| `razonamiento` | 0,4 | **0,4108** | **0,5000** |
| `calibracion` | 0,2 | **ausente** | **0,0000** |

$$\text{nota} = 0{,}5 \times 0{,}6056 + 0{,}5 \times 0{,}4108 = \mathbf{0{,}5082} \;\; (\text{publicado: } 0{,}5082)$$

El reparto es `0,4 / 0,8 = 0,5` y está declarado en el código; lo que no viajaba era la fórmula.
**Precio de la ausencia:** con la calibración sin medir, la nota puede moverse en
**`[0,4066, 0,6066]`**. **No se rellena el hueco** (R124): se publica el rango y el comando que lo
mediría (`scripts/medir-calibracion-v96.py`, que no existe y está declarado como propuesta).

### 2 · La contradicción de `depuracion`, resuelta (T19)

El mismo artefacto publicaba `acierto 0,40` (8 correctas del modelo) y **0 correctas de la
referencia**. No era un error de ninguna de las dos: **son dos sujetos distintos** y el juez los
puntúa por componentes distintos.

| quién | nota | `correccion` | `razonamiento` | caracteres |
| --- | ---: | ---: | ---: | ---: |
| **la referencia** (respuesta de oro) | **0,6000** | **1,0000** | **0,2000** | **22** |
| **el modelo** | **0,6415** | 0,5994 | **0,6837** | **406** |

**La respuesta de oro saca `correccion = 1,0000` y no aprueba.** Falla por `razonamiento`: una
respuesta de 22 caracteres no declara pasos. **El modelo escribe 18 veces más y aprueba con
`correccion 0,60`.**

### 3 · El componente que decide es longitud (T20)

Sobre **las 140 tareas** del banco, con el juez vigente:

$$r(\text{caracteres}, \texttt{razonamiento}) = \mathbf{+0{,}6598} \qquad r(\text{caracteres}, \texttt{correccion}) = \mathbf{+0{,}1093}$$

**`razonamiento` es, en buena parte, un proxy de longitud. `correccion` no lo es.** Un factor de
determinación de `0,66² = 0,44` no dice que *solo* mida longitud —mide algo más—, pero sí dice que
**la mitad de su varianza se explica por cuánto escribe el modelo**.

**Veredicto, y es uno de los tres (R75, no hay cuarto):**

> **`el juez mide formato y no corrección`** en `depuracion` y `creatividad`.

Se descarta `el banco está mal formado`: `matematicas` acierta **20 de 20** respondiendo la
referencia, y su `razonamiento` con 14 tokens es alto. Se descarta `el juez está bien y la categoría
no es graduable`: eso es cierto para `creatividad` (techo 0,6000) y **no** para `depuracion`, donde
el techo es bajo **por la forma de la referencia**, no por la tarea.

### 4 · Lo que esto le hace a la tesis de la ronda

$$68{,}52 + \underbrace{(\Delta\text{tokens})}_{\text{sube si escribes menos}} + \underbrace{(\Delta\text{nota} \times 0{,}04 \times 100)}_{\text{baja si escribes menos}}$$

**Los dos ítems que esta ronda quería mover (`tokens_por_tarea` y `calidad_del_banco`) tiran en
direcciones opuestas, y el que los ata es el juez.** Con `r = 0,66`, cortar tokens cuesta nota casi
por construcción.

**La predicción P4 —«`razonamiento` sube ≥ +0,06 con ≤ +15 tokens»— queda en riesgo alto de
falsación, y se dice antes de medirla** (fase 4). Si se falsa, no es un fracaso de la ronda: es la
segunda mitad de su resultado, y se publica con su tabla (R108).

### 5 · Lo que NO se hace

- **No se toca el juez.** R111 lo valida a **92,02 %** de detección con **0 falsos positivos** sobre
  corrección. Cambiar el componente de `razonamiento` para que premie estructura es **reabrir la
  ronda 86** y se declara `propuesta_con_ADR` con su coste, no se hace de paso.
- **No se rellena `creatividad`.** Se emite la hoja ciega (20 filas, **vacías**, selladas con
  `sha256 a1ff3099…`) y el ingestor **se niega** a aceptar etiquetas sin persona o a medias. El
  hueco sigue declarado (R125).
- **No se reescribe el ADR 0208.** Se enmienda aquí, al lado (R123).

## Consecuencias

- **La tesis de la ronda cambia de sujeto:** no es «la nota se paga en estructura» sino **«el juez
  paga la longitud»**. La ronda puede seguir buscando un formato que pague menos por lo mismo, pero
  ya sabe **contra qué** compite, y lo escribe.
- **`razonamiento` queda en el punto de mira del prompt 96** con una cifra: `r = 0,6598`,
  `R² = 0,44`. Si el prompt 96 quiere atacar `calidad_del_banco` en serio, **el cuello es este
  componente**, y arreglarlo es `propuesta_con_ADR`.
- **R165 entra en la puerta** (`--solo-formula-efectiva`, paso 143) y **sabe fallar**: sin
  `pesos_efectivos`, o si no suman 1,00, o si la nota recalculada no coincide, sale en rojo.
- **La fase 4 se hace con el juez actual y con esta cifra delante.** Un formato que suba
  `calidad_del_banco` sin subir tokens **tiene que ganarle al proxy**, y eso es exactamente lo que
  P4 pone a prueba.
