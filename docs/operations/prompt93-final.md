# Prompt 93 · cierre final · el contrato tiene tres parámetros

> **Ronda 93** · 84 tickets · 10 fases · **419 generaciones declaradas, 409 gastadas**
> Release **`v4.3.11`** · capacidad **68,23 → 69,07** (**+0,84** frente al release anterior,
> **+0,15** frente a la base de R38)

## 1 · Las siete predicciones, una por una

| # | predicción | criterio de falsación | medido | veredicto |
| --- | --- | --- | --- | :---: |
| **P1** | el `throughput` sube a **≥ 0,40** al separar la unidad | < 0,10 → no era un problema de unidad | **0,432297** (0,013835 antes) | **cumplida** |
| **P2** | el contrato elimina el truncamiento **y** sube la nota | nota sin subir → el tope no era el cuello | trunca **0,00 %** pero Δnota **+0,0223** (n=35) | **falsada** en la nota |
| **P3** | el tope por defecto **64** es menor que **96** | ≥ 96 → el defecto no existe | **64 < 96**, 85,71 % truncado | **cumplida** |
| **P4** | el banco compuesto **sube** el acierto | baja → componer no ayuda con este comparador | **8 → 6** | **falsada** |
| **P5** | la composición sube con el tope | sube composición y baja acierto → no es mejora | componen **20 → 23**, acierto 6 → 4 | **falsada** |
| **P6** | la ronda alcanza **70,92** | < 70,92 → `v4.3.11` | **69,07** | **falsada** |
| **P7** | el traspaso repite **0** fases y salta **0** | > 0 → el ledger no sirve | **0 / 0** en las diez fases | **cumplida** |

**Tres cumplidas y cuatro falsadas.** Las cuatro falsadas son la información de la ronda: tres de ellas
dicen lo mismo desde tres ángulos distintos —**quitar el truncamiento no mejora lo que se acierta**— y
la cuarta dice que **+0,84 no son +2,00**.

### El defecto está cerrado; el umbral que se escribió para medirlo, no

| lo que se quería arreglar | antes | después | ¿arreglado? |
| --- | ---: | ---: | --- |
| el contrato de generación tiene tres parámetros y **el segundo trunca** | 64 por defecto | **512, sellado** | **sí** |
| el banco mide una combinación que el producto no ejecuta | instrucción del banco ≠ del binario | **un solo artefacto manda** | **sí** |
| el 85,71 % de las respuestas sale truncado | 85,71 % | **0,00 %** | **sí** |
| el `throughput` mezcla tokens y tareas | 0,013835 | **0,432297** | **sí** |
| la nota sube al quitar el truncamiento | 0,6535 | 0,6758 | **no** (+0,0223, n=35) |

**Cuatro de cinco arreglados y el quinto medido como nulo.** Se publican juntos porque el valor de la
ronda está en esa separación: el instrumento dejó de truncar y la cifra **no** se movió con ello.

## 2 · El recuento de los 84

| fase | tickets | estado | generaciones | real |
| --- | ---: | --- | ---: | ---: |
| 0 · baseline, contrato y reglas | 9 | **9 cerrados** | 0 | 3,5 h |
| 1 · los tres parámetros, caracterizados | 8 | **8 cerrados** | 0 | 2,0 h |
| 2 · la unidad del `throughput` | 9 | **9 cerrados** | 0 | 1,5 h |
| 3 · el brazo truncado, re-medido | 9 | **9 cerrados** | 175 | 9,0 h |
| 4 · el sesgo medido y su dirección | 8 | 3 cerrados · **5 `propuesta_con_ADR`** | 0 | 2,5 h |
| 5 · los cuatro bancos compuestos | 10 | 5 cerrados · 3 `propuesta_con_ADR` · **2 falsados** | 234 | 4,5 h |
| 6 · el ítem compuesto y la deuda `V90-4` | 8 | 6 cerrados · 2 `propuesta_con_ADR` | 0 | 1,5 h |
| 7 · capacidad, ejes y tablero | 8 | 6 cerrados · 1 falsado · 1 `propuesta_con_ADR` | 0 | 1,5 h |
| 8 · auditoría de conclusiones y huecos | 8 | 7 cerrados · 1 `propuesta_con_ADR` | 0 | 1,5 h |
| 9 · techo, hardware y release | 7 | **7 cerrados** | 0 | 1,5 h |
| **total** | **84** | **69 cerrados · 12 `propuesta_con_ADR` · 3 falsados · 0 prohibidos** | **419 declaradas / 409 gastadas** | **~29 h** |

**Las 10 generaciones no gastadas** son el margen de la fase 5: el banco tiene **39 piezas** y
`39 × 6 celdas = 234`, no 244. Las otras diez no se podían gastar sin inventar piezas, y **R157
prohíbe tomarlas prestadas de la fase siguiente**. El margen sin repartir del presupuesto (**81**)
tampoco se tocó: no apareció un hueco de instrumento que lo justificara.

**Los tres `falsado` no son tickets fallidos.** Son tickets cuya hipótesis se cerró **con una tabla**,
que es lo que R51 pide: componer no sube el acierto (T50 y T51 de la fase 5) y la ronda no llega a
70,92 (T67 de la fase 7).

## 3 · Lo que la ronda entrega al árbol

| artefacto | qué fija |
| --- | --- |
| `examples/contrato-definitivo-v93.json` | **los tres parámetros**, con `sha256_conjunto` recalculable |
| `examples/banco-compuesto-v93.json` | **234 filas** de 39 piezas × 6 celdas, sellado antes de medir (R72) |
| `examples/comparador-longitud-v93.json` | el comparador A/B y su longitud media (193,6 → 923,3) |
| `examples/rampa-compuestas-v93.json` | la rampa del ítem nombrado, 1/4 a 4/4 |
| `examples/capacity-delta-v93.json` | R38 contra **68,92**: **+0,15** |
| `docs/operations/techo-v93.md` | el techo **30,93** y **20,5952** alcanzable |
| `docs/adr/0199`–`0203` | contrato, unidad de la meta, brazo truncado, prioridad de presupuesto, release |

**Los tres parámetros que el título nombra** son la instrucción (con su huella), el **tope de tokens**
(512) y la plantilla de completion (`completion-crudo`). El defecto era que **el segundo truncaba** y
nadie lo había declarado; ahora vive en un artefacto sellado y el arnés lo obedece
(`arnes.MAX_TOKENS = tope`), que es la diferencia entre un parámetro declarado y un parámetro que
gobierna.

## 4 · Las cinco reglas nuevas y su comprobación

| regla | qué impide | comprobación |
| --- | --- | --- |
| **R154** | que un contrato se declare sin sello recalculable | `check-rules.py` recalcula el `sha256_conjunto` |
| **R155** | que el arnés tenga su propio tope | el medidor asigna el tope del contrato |
| **R156** | publicar una composición sin control de barajado | el banco compuesto lleva su control |
| **R157** | sumar dos tablas del mismo gasto | `presupuesto-v93.md` §5 es una **lista** |
| **R158** | que una etiqueta humana la ponga el sistema | la hoja ciega y el ingestor, no la etiqueta |

**70 de 158 reglas gobiernan** y las cinco nuevas **saben fallar**: `todas-las-reglas-v93.py` pasa en
verde, y dos de ellas se hicieron fallar a propósito para comprobarlo (fase 8).

## 5 · La puerta

**137 pasos** en local · **132** con `SKIP_RUST=1` · **130** con `SKIP_PYTHON=1` · **125** con las dos.
El cuarto **se deriva** (`137 − 5 − 7 = 125`) porque escrito a mano se quedó corto en las cuatro rondas
anteriores, y el §6 de este prompt volvió a escribirlo mal (**124**). El log de cada push acaba en
`[137/137]`, que es lo único que R110 acepta como verde.

## 6 · Lo que la ronda deja abierto, con dueño y cifra

1. **La condición escrita del ítem nombrado ya no es creíble.** `tareas_compuestas_resueltas` declara
   `0,029 → 0,53`; la rampa mide que eso exige **32,3 de 61** tareas resueltas y hoy se resuelven **7**.
   Dueño: la ronda 94, con la obligación de reescribir la condición con la rampa medida (R124).
2. **El comparador mide menos de lo que su nombre dice.** El comparador por contención da **0 en los dos
   volcados**; la cifra publicada mide «el último dígito coincide». Dueño: ronda 94, con ADR.
3. **Las 21 etiquetas humanas siguen sin poner** (R125). El hueco se declara; no se rellena (T75).
4. **El hardware sigue bloqueado al 0 %**: ARM64 nunca se ha compilado, el laboratorio Docker no se
   ejecuta, no hay segunda máquina. Comprarla **no** abre la condición A (80 %) y cuesta **108 USD por
   punto**. Dueño: el titular (R148, condición B).

## 7 · El bloque de cierre

```text
RONDA 93 · el contrato tiene tres parámetros y el segundo trunca
capacidad  68,23 -> 69,07   (+0,84 release · +0,15 base R38 · objetivo 70,92 NO)
release    v4.3.11          (ADR 0203: no hay minor, R38 pide +2,00)
tickets    84 = 69 cerrado + 12 propuesta_con_ADR + 3 falsado
generación 419 declaradas / 409 gastadas / 81 de margen intacto / tope 500
puerta     137 / 132 / 130 / 125   (el cuarto derivado, 137 - 5 - 7)
predicción P1 OK · P2 X · P3 OK · P4 X · P5 X · P6 X · P7 OK
entrega    contrato sellado y gobernando · truncamiento 0,00 % · throughput con unidad
abierto    la condición 0,029 -> 0,53 exige 32,3 de 61; hoy 7 (ronda 94)
```
