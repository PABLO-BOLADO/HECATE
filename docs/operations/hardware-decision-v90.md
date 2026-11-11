# La decisión de hardware, con cifra y con recomendación (v90 · T69)

> **`superado_por` [`hardware-decision-v91.md`](hardware-decision-v91.md) (ronda 91, R148).** La
> condición 1 pasó de 62,94 % a **56,55 %** y la recomendación se re-emite. Este documento **no se
> reescribe** (R123).

> **Artefacto de T69** y el documento que **R141** exige: cuatro secciones y **cuatro tablas**, y una
> recomendación explícita que sea **una** de tres —comprar, no comprar o esperar— y no un «depende».

## 1 · Lo que es alcanzable sin hardware

Todo lo que la ronda 90 ha medido se ha medido **sin comprar nada**. Esta tabla es la prueba de que el
bloqueo de hardware **no** es el bloqueo del trabajo de software.

| se midió en la ronda 90 | con qué | ¿hardware nuevo? |
|--- | --- | :---: |
| el pool de 2 y la consulta adaptativa (12 tickets) | volcado de 840 respuestas ya existente | **no** |
| `cobertura_coste` con la curva a cuatro tamaños | banco ciego `ciego-1-v82.json` | **no** |
| la latencia con 5 repeticiones y su Δ mínima | `llama-server` local | **no** |
| la calidad con el juez de 3 componentes | 840 respuestas re-puntuadas | **no** |
| el overhead por capas (5 capas, 35,94 ms) | `GET /tokenize`, eco TCP, `POST /detokenize` | **no** |
| el tablero, la antigüedad de la fuente y las 7 reglas nuevas | los artefactos del repositorio | **no** |

**Cero generaciones nuevas en las fases 4, 5 y 6.** El cuello de la ronda no ha sido el hardware: ha
sido el instrumento.

## 2 · Qué cambia exactamente con una placa

| pieza | qué pregunta desbloquea | qué ítem mueve | cuánto |
|--- | --- | --- | ---: |
| **Jetson Orin Nano Super** (ARM64, GPU) | ¿una célula con GPU gana a una de CPU en este banco? | `capacidad_solo_tejido` (0,375) | sin medir |
| **Radxa Cubie A7Z** (ARM64, 8 GB) | ¿el tejido tolera un nodo que sólo hace `ingress`? | `nodos_fisicos` | **+1,67** |
| **las dos** | vía C: dos `uname -a` distintos y reales | `nodos_fisicos` a 3/3 | **+3,33** |

`nodos_fisicos()` cuenta **1** (esta máquina) más una placa por cada documento de operaciones que
guarde la salida **literal** de `uname -a`. La meta son **3**. Hoy es **1 de 3**: estado **0,333**,
peso 0,05, aporta 0,0167.

**Con las dos placas documentadas, el ítem pasa a 1,000 y aporta 0,0500: +3,33 puntos.** Es el bloque
de capacidad más grande que queda, y por sí solo supera los **+2,00** de R38.

## 3 · Lo que cuesta, y lo que no compra

| concepto | coste | qué compra | qué **no** compra |
|--- | ---: | --- | --- |
| Jetson Orin Nano Super (8 GB, ARM64, 67 TOPS) | ~$249 | ARM64 real, célula con GPU, perfil medido | el rol de *first responder* barato |
| Radxa Cubie A7Z (8 GB, Allwinner A733) | ~$60 | ARM64 barato, *ingress* siempre encendido | inferencia: RAM justa |
| fuente, cables, adaptadores, microSD | ~$51 | — | — |
| **total** | **~$360** | vía C completa (≥2 placas con `uname -a`) | heterogeneidad de centro de datos |

**$360 por +3,33 puntos**, que en puntos por dólar es la mejor operación del backlog abierto. Ese es el
número que hace que la compra valga la pena **el día que la condición A lo permita**; hoy no lo permite,
y §4 dice por qué.

## 4 · La recomendación

> ## **Esperar. No comprar todavía.**

Y la razón es una sola: **la condición A del [ADR 0061](../adr/0061-hardware-deferred.md) no se cumple**,
y esa es la única puerta técnica que existe.

### Las condiciones reales del ADR 0061, una por una

El ADR 0061 no dejó cinco condiciones sueltas: dejó **una condición A de cuatro partes, que se exigen
a la vez**, y una **condición B** que es una decisión del titular. Se leen literalmente:

| condición A (las cuatro a la vez) | exigido | en el ADR 0061 | **hoy** | ¿cumple? |
|--- | ---: | ---: | ---: | :---: |
| **1** · capacidad, con los umbrales de `v4.1.0` | ≥ 80 % | 64,74 % | **62,94 %** | **no**, y **más lejos** |
| **2** · motor con 14 mejoras medidas y `delta > 0` | 14 de 14 | 8 de 14 | **8 de 14**, sin re-medir en la ronda 90 | **no** |
| **3** · 4 transportes con `interfaces_de_primera` | ≥ 0,60 | 0,40 | **1,000** | **sí** |
| **4** · cascada | ≤ 25,0 tok y nota ≥ 0,60 | 20,8 tok / 0,6002 | **20,8 tok / 0,6002**, sin cambio | **sí** |

**Dos de cuatro, y la que falta de largo es la primera.** El ADR 0061 la eligió como la condición que
mide «el software ya no da más de sí», y hoy está **1,80 puntos por debajo** de donde estaba cuando se
escribió: 64,74 → **62,94** con los mismos umbrales. Se comprueba con

```
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
{"capacidad_con_umbrales_base": 62.94, "linea_base": 64.74, "cumple": false}
```

Comprar ahora sería comprar **contra** la condición del propio ADR que gobierna la compra.

### Lo que sí ha cambiado, y por qué no desbloquea nada

La ronda 90 ha medido el **overhead por capas**: `overhead_hecate_ms` = **35,94 ms** sobre una
inferencia de **324 ms**, el **11 %**. Es un dato nuevo y bueno, y **no es una de las cuatro
condiciones de A**. Desbloquea una pregunta distinta —«cuánto añade la placa a un sistema ya
optimizado»— que **sigue siendo la pregunta buena** y que el ADR 0061 dejó escrita como el sentido de
A.

Es exactamente el error que este ADR no va a cometer: **sustituir la condición que hay por la condición
que uno acaba de medir.** ADR 0061 dice «las cuatro a la vez»; tener una quinta medida no la cambia.

### La condición B, que no decide el código

El ADR 0061 tiene una segunda puerta: *«Decisión explícita del usuario. Es un acto suyo, no del
código. Si la pide, se hace, y entonces se declara en el ADR correspondiente que el hardware entró por
decisión y no por criterio técnico.»*

**Este documento no puede invocarla.** Lo que sí puede hacer es dejar la cuenta hecha para el día en
que se invoque, y está hecha: **~$360 → +3,33 puntos** (ver §3 y
[`hardware-coste-v90.md`](hardware-coste-v90.md)), con el escenario malo inocuo (si las placas no
arrancan o no se documentan, el ítem se queda en 0,333 y lo perdido son los $360).

Si el titular la invoca, la frase que hay que escribir en el ADR de entrada es, literalmente, la del
0061: *«la placa entra por decisión del titular, no porque el software esté listo»*.

### Por qué no «no comprar»

`no comprar` es una respuesta distinta de `esperar` y sería falsa: las condiciones 3 y 4 **sí** están
cumplidas, el overhead está medido y el retorno por dólar es el mejor del backlog. Lo que ocurre es que
**todavía no toca**, y `esperar` dice eso sin cerrar la puerta.

### Qué habría que mover para pasar a `comprar`

| condición | hoy | exigido | qué la mueve |
|--- | ---: | ---: | --- |
| 1 · capacidad con umbrales de `v4.1.0` | 62,94 | ≥ 80 | el mismo trabajo que persigue R38, y hoy va en la dirección contraria |
| 2 · mejoras del motor | 8 de 14 | 14 de 14 | seis palancas más con `delta > 0` medido |

**Ninguna de las dos se compra con dinero**, que es justamente el punto del ADR 0061.

**Riesgo declarado del `esperar`.** Esperar también tiene coste: los cuatro tickets de hardware siguen
abiertos y `nodos_fisicos` se queda en 0,333 aportando 0,0167. Ese coste está cuantificado en
[`hardware-coste-v90.md`](hardware-coste-v90.md) §4 y es de **3,33 puntos** que no se cobran. Se paga a
sabiendas, porque la alternativa es comprar contra la propia cerradura.

## 5 · Lo que este documento no afirma

- **No afirma** que las placas den +3,33 por estar compradas. Dan +3,33 **cuando las dos estén
  documentadas**, y ese es el criterio de cierre de `C3` y `C4`.
- **No afirma** que se vayan a comprar. La recomendación es **esperar**, y la compra entra sólo por la
  condición B del ADR 0061.
- **No afirma** que R38 se vaya a cumplir con esto solo. 69,85 + 3,33 = **73,18**, por encima de 70,92.
  Es una proyección aritmética, no una medición: la medición exige las placas.
- **No promete ARM64 compilado.** La ruta de compilación cruzada sigue bloqueada en `ring` (ADR 0054),
  y compilar en placa es otra cosa que compilar para placa.
- **No cambia el estado del backlog.** `C3`, `C4`, `P68-16` y `P68-20` siguen abiertos, con dueño y
  fecha, y siguen `bloqueado_decisión` con `deadline: "cuando A o B"`.
- **No reescribe el ADR 0061.** Sus cuatro condiciones siguen siendo las que son; lo que se corrige aquí
  es una tabla de este documento que las había inventado.

## 6 · La cuenta, en una línea

> **~$360 compran +3,33 puntos y cerrarían `C3` y `C4`, pero la condición A del ADR 0061 sigue en 2 de
> 4 —capacidad 62,94 % frente a 80 %— y hoy está más lejos que cuando se escribió el ADR, así que la
> recomendación es esperar. La compra sólo entra por la condición B, que decide el titular y que
> obliga a declarar que no entra por criterio técnico.**

## 7 · Corrección declarada

La primera versión de este documento (§4) tabulaba «las cinco condiciones del ADR 0061» y marcaba
**cuatro cumplidas**, con el overhead como la que desbloqueaba. **Era falso**: el ADR tiene cuatro
condiciones en A más la B, y el overhead no es ninguna de ellas. La tabla corregida es la de §4, y el
error se registra como defecto de la fase 7 en
[`fase-7-closures-v90.md`](fase-7-closures-v90.md). Se corrige el documento, no el ADR.
