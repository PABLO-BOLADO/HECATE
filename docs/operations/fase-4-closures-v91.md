# Fase 4 · las dos reglas que no gobiernan (T45–T54)

> Cierra la fase 4 de la ronda 91. Dos cosas que el árbol daba por buenas dejan de serlo: un eje que
> premia acertar menos y una regla que comprueba que la excepción esté escrita en lugar de que la
> prohibición se cumpla. Las dos correcciones **bajan la cifra 6,39 puntos**.

## 0 · Lo que esta fase cambia

| | antes | después |
| --- | ---: | ---: |
| capacidad | **69,85** | **63,46** |
| `cobertura_coste` | aporta 2,6856 | **retirado, aporta 0** |
| `tokens_por_tarea` | 0,742574 | **0,2415** |
| `latencia_p50` | 0,500157 | **0,1342** |
| R136 | verde sin gobernar | gobierna por decisión (ADR 0190) |

La cifra **baja**, y se publica la bajada (R11). No hay lectura de esto como mejora: es el precio de
que el número signifique algo, y llega después de que la ronda falsara tres de sus predicciones.

## 1 · T45 · la curva completa de `cobertura_coste` (R144)

`scripts/measure-curva-eje-v91.py` recorre `k` de 1 al tamaño del pool sobre el banco ciego **ya
respondido** y el pool **ya puntuado**: **cero generaciones**, porque cambiar `k` es elegir cuántas
respuestas se componen, no responder nada.

| `k` | resueltas | coste (tokens) | tejido | estado |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 37 | 3 214 | 11,5121 | **0,860460** |
| 2 | 43 | 4 787 | 8,9827 | **0,671403** ← el publicado |
| 3 | 43 | 7 461 | 5,7633 | 0,430772 |
| 4 | 43 | 9 787 | 4,3936 | 0,328395 |
| 5 | 43 | 13 024 | 3,3016 | 0,246775 |
| 6 | 45 | 19 301 | 2,3315 | **0,174266** |

`router` = 43 resueltas / 3 214 tokens = **13,379**, re-medido en el mismo acto.

## 2 · El detalle que casi deja el eje dentro

El pool declara **7** celdas y solo **6** tienen respuesta. La primera versión recorría `k = 1..7` y
la fila `k = 7` **repetía** la de `k = 6` —45 resueltas, 19 301 tokens, mismo estado—. Con dos filas
iguales al final la monotonía **estricta** fallaba y el script escribía:

```
estado decreciente en k: False · resueltas suben: True
invertido: False · entra_en_la_formula: True
```

El eje **se quedaba dentro** por un artefacto del tamaño declarado del pool. Es la misma clase que el
ADR 0185 persigue, esta vez dentro del medidor que se escribió para encontrarla. La defensa: la curva
se corta donde el coste deja de crecer, y el artefacto publica `tamano_declarado_del_pool: 7`,
`tamano_efectivo: 6` y el motivo. Un `k` que no añade ni una celda no es un punto: es el mismo punto
pedido otra vez.

## 3 · T46 · ¿es invertida?

**Sí, y estrictamente.** El estado baja en los seis puntos mientras las resueltas suben de 37 a 45. El
campo `invertido` lo escribe el script (ADR 0185, condición 2), no una persona, y
`entra_en_la_formula` se escribe en el mismo acto para que no puedan discrepar.

## 4 · T47 · la consecuencia para la cifra

$$(0{,}671403 - 0) \times 0{,}04 \times 100 = -2{,}6856$$

De los **+0,93** que la ronda 90 se apuntó con este eje, **+0,9215** salieron de este cociente. Al
retirarlo se va el **aporte entero** (2,6856), no solo el delta de aquella ronda: el eje llevaba
pesando desde que se recableó en la 90. **El peso no se redistribuye** (R121).

## 5 · T48 · el ADR de corrección (`V90-3`)

`docs/adr/0189-cobertura-coste-correction.md`. Cierra `V90-3`: el eje no entra, su estado medido se
conserva publicado, el ítem sigue visible con estado 0 y el motivo al lado, y
`eje-cobertura-v90.json` queda `superado_por` el nuevo. **No** se elige una fórmula mejor —eso sería
diseñar el instrumento sabiendo qué resultado tiene que dar— y **no** se retira para siempre.

## 6 · T49 · R136 ejecutada (R145)

```
. fuente vigente: 7 items retirados, todos declarados en un ADR
```

**Verde.** El ADR 0186 anticipaba que seguiría roja hasta esta decisión. No lo estaba, y ese verde es
el hallazgo: la condición de fallo de R136 es *«hay ítems retirados que ningún ADR nombra»*, y el ADR
0174 los nombra a los siete. **R136 comprueba que la excepción esté documentada, no que la prohibición
se cumpla.** Su condición de fallo dejó de ser alcanzable en cuanto alguien escribió la excepción.

No se cambia R136 a mitad de ronda: sería reescribir el termómetro después de leerlo. Se cambia el
**árbol** (T50), que es lo que la regla pretendía gobernar.

## 7 · T50 · la decisión de `V90-1`

**Se cobran los dos ítems que esta ronda ha vuelto a medir sobre el producto.**

| ítem | valor medido | estado | Δ |
| --- | ---: | ---: | ---: |
| `tokens_por_tarea` | **62,12 tok** | 0,2415 | **−1,5033** |
| `latencia_p50` | **10 657,3 ms** | 0,1342 | **−2,1959** |
| | | | **−3,6992** |

Fuente: `examples/latencia-v91.json`, brazo A (el producto: petición cruda, sin mensaje de sistema,
tope de 64), con **Δ mínima declarada de 4 716,5 ms** y tres corridas de tokens idénticas.

**Por qué estos dos y no los siete.** Los otros cinco (`calidad_del_banco`, `acierto_del_banco`,
`calibracion`, `cobertura_de_categorias`, `robustez_en_dificil`) siguen midiéndose con el juez de un
componente sobre `intelligence-scaling.json`. Cobrarlos usaría una cifra **estimada**, y una cifra
estimada cobrada no se distingue de una medida. Quedan con su procedencia escrita.

**Por qué se cobra ahora.** R14: si cambia el instrumento, es un sistema distinto y se declara —
cobrar **es** esa declaración. Y retirar un eje por invertido mientras 9 puntos de peso siguen sobre
un instrumento retirado sería aplicar la misma corrección a medias.

## 8 · T51 · el recuento de reglas (R145)

`docs/operations/reglas-que-gobiernan-v91.md`: **`creadas = 7 · gobiernan = 7 · no = 0`**. Las siete
(R142 a R148) son los pasos 121 a 127 del gate, y cada una se probó **a la inversa** con un artefacto
malo: **7 de 7 en rojo**.

## 9 · T52 · la capacidad con las correcciones

| | capacidad | sumando |
| --- | ---: | ---: |
| ronda 90 publicada | 69,85 | |
| `V90-3` · eje retirado | 67,16 | **−2,6856** |
| `V90-1` · tokens | | −1,5033 |
| `V90-1` · latencia | | −2,1959 |
| **ronda 91** | **63,46** | **−6,39** |

`examples/capacidad-correcciones-v91.json` lleva los tres estados, el sumando de cada corrección y el
comando que reproduce cada uno.

### Lo que **no** se cobra, y por qué

**La palanca del formato corto.** T43 decide adoptar la variante de 10,25 tokens, que valdría **+6,15**
(tokens +2,05, latencia +4,10) y costaría **−2,03** de nota. **No se cobra**: R8 exige que el ticket
cambie la respuesta del binario, y `crates/core/hecate-node/src/ingress.rs` sigue **sin** enviar la
instrucción de brevedad. El producto sigue escribiendo 62,12 tokens. Cobrarla sería cobrar un cambio
que no está en el camino de la petición — la lección del prompt 62 con otro traje.

La proyección queda publicada y marcada como proyección.

## 10 · T53 · el documento de reglas

`docs/operations/reglas-que-gobiernan-v91.md`, con la tabla de las siete, su paso en el gate, su
prueba inversa y el caso de R136 explicado.

## 11 · T54 · consolidación

```bash
.venv/Scripts/python.exe scripts/measure-curva-eje-v91.py          # la curva, 0 generaciones
.venv/Scripts/python.exe /c/tmp/retira-cobertura-v91.py            # el retiro y el recableado
.venv/Scripts/python.exe scripts/compute-capacity.py               # 63,46
.venv/Scripts/python.exe scripts/build-capacidad-correcciones-v91.py
.venv/Scripts/python.exe scripts/check-rules.py                    # las 12 + las 7
bash scripts/preflight.sh
```

| artefacto | qué contiene |
| --- | --- |
| `examples/curva-eje-v91.json` | los seis puntos de `k`, con `invertido` escrito por el script |
| `examples/eje-cobertura-v91.json` | el eje con `entra_en_la_formula: false` y la curva como prueba |
| `examples/capacidad-correcciones-v91.json` | las tres capacidades y el sumando de cada corrección |
| `docs/adr/0189-*.md`, `0190-*.md` | las dos decisiones, con su precio |
| `docs/operations/reglas-que-gobiernan-v91.md` | el recuento: 7 de 7 |

## 12 · Estado de las predicciones

| predicción | veredicto |
| --- | --- |
| **P1** | **cumple** (fase 3): 10,25 ≤ 14 tokens |
| **P2** | **falsada** (fase 2 y 3): 0,4592 < 0,48 |
| **P3** | **falsada** (fase 1) |
| **P4** | no se toca en esta fase |
| **P5** | **falsada** (fase 1): −3,699, y **esta fase la cobra** |
| **P6, P7** | pendientes |

## 13 · Lo que esta fase deja dicho

1. **Un `k` que no añade celda no es un punto de la curva, y dos filas iguales al final desactivan la
   monotonía estricta.** El medidor escrito para encontrar la inversión casi la esconde. Lo que la
   salvó fue imprimir la curva entera y mirarla: los números salían repetidos.
2. **Una regla verde puede estar midiendo la excepción.** R136 no comprobaba lo que su texto dice:
   comprobaba que la excepción estuviera escrita. Su condición de fallo murió el día que alguien
   documentó el incumplimiento, que es justo lo que la regla venía a impedir.
3. **Cobrar lo que se ha medido y no cobrar lo que se ha estimado** es una distinción que hay que
   aplicar ítem por ítem. Cobrar los siete habría sido más «coherente» y habría metido una cifra
   estimada en la fórmula con el mismo aspecto que una medida.
4. **Una decisión adoptada no es una decisión cobrada.** T43 adopta el formato corto; el binario no
   sabe nada todavía. La diferencia entre un módulo que existe y uno que activa es una línea en
   `ingress.rs`, y se mide.
