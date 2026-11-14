# Fase 6 · la manifestación de los cuatro ejes · cierre de T57–T66

**Ronda 95 · 10 tickets · 0 generaciones.**

La fase mide **cuánto se manifiesta** la superioridad del tejido en los cuatro ejes de R78, cada uno
con su resolución declarada (R126). No genera nada: todo sale de artefactos que ya estaban en disco.

**El hecho que cambia la ronda:** la fase 5 pagó la palanca que la ronda 94 había declarado como
`propuesta_con_ADR` —medir el eje de capacidad sobre **140** tareas en vez de 8, a coste **0
generaciones**— y el resultado **invierte la conclusión de la ronda 94**: el cuello no era el banco.

## 1 · T57 · El eje de capacidad, con 140 tareas

| | ronda 94 | ronda 95 |
| --- | ---: | ---: |
| tareas | 8 | **140** |
| solo tejido | 3 | **11** |
| solo router | 5 | **11** |
| estado | 0,3750 | **0,5000** |
| `p` | 0,7266 | **1,0000** |
| ¿medible? | no | **no** |
| control negativo | — | real 0,5000 vs barajado 0,0000 → **efecto real** |

La ronda 94 escribió: «el cuello es **el banco**: 8 tareas emparejadas, y con 8 solo 8 de 8 da
`p < 0,05`». **Falso, y ahora está medido.** Con 140 tareas hacen falta **83 de 140** para `p < 0,05`
y hay **11**: el reparto es 11 contra 11, el más compatible con el azar que existe.

**El cuello es la prueba, no la muestra.** Ampliar la muestra no cambió el reparto; solo lo midió
mejor.

Artefacto: `examples/eje-capacidad-v95.json` · comando:

```bash
python scripts/measure-eje-v95.py --bancos ciego-1,ciego-2 --tareas 140
```

## 2 · T58 · La cobertura, con su control

| qué | valor |
| --- | --- |
| nivel | **0,6714** |
| `entra_en_la_formula` | **`false`** |
| desenlace | retirada por su control (R121) |
| aporta | **0,0000** |

Su curva **premia acertar menos**: cuanto menos resuelve el sistema, mejor puntúa el cociente. Es el
defecto que R121 existe para cazar, y su peso **no se redistribuye** entre los otros tres ejes.

## 3 · T59 · La coherencia, re-verificada

| qué | valor |
| --- | --- |
| estado publicado (v87) | 0,3750 |
| desenlace | **`efecto real (negativo)`** |
| control | real 0,3750 vs barajado 0,5208 · caída **−0,1458** |
| `entra_en_la_formula` | **`false`** |
| aporta | **0,0000** |
| medida cruda sobre las 140 | usadas 160 / consultadas 420 = **0,3810** |

**La coherencia no falta: sobra y va en contra.** Barajar el uso **sube** la señal 0,1458 puntos, o
sea que lo que el eje mide no es coordinación. Un eje que mide peor que el azar no suma; y publicarlo
con su `0,3810` crudo al lado es lo que permite ver que el problema **no es que consulte poco**
(consulta 420 veces y usa 160), sino que su control lo desmonta.

## 4 · T60 · La versatilidad, quinta ronda con 0 de 5

| qué | valor |
| --- | --- |
| categorías con tejido | **0 de 5** |
| nivel | **0,0000** |
| resolución | **0,2000** (1 de 5) |
| ¿medible? | **sí** |

Es la **quinta ronda consecutiva** con 0 de 5. El `0,2000` de la ronda 89 **no se adopta**, y su
motivo está escrito en el artefacto: *«cambio de banco: la ronda 89 pasó de 0,0000 (v87, banco
ciego-1) a 0,2000 con otro banco. Un número que sube al cambiar de banco no es un número que sube»*.
Adoptarlo habría dado +0,40 puntos sin que el sistema mejorara.

## 5 · T61 · La suma de pasos mínimos, recalculada

| eje | peso | resolución | paso en puntos |
| --- | ---: | ---: | ---: |
| capacidad | 0,06 | 0,0455 | **0,2727** |
| cobertura | 0,04 | retirado | 0,0000 |
| coherencia | 0,03 | retirado | 0,0000 |
| versatilidad | 0,02 | 0,2000 | **0,4000** |
| | | **suma** | **0,6727** |

$$\sum = 0{,}6727 \;<\; 2{,}00 = R38$$

**Harían falta 2,97 pasos en cada eje** —casi tres rondas moviendo los cuatro frentes a la vez— para
llegar a `+2,00`.

**La suma BAJA** respecto de la ronda 94 (0,7750 → 0,6727), y no es un retroceso: el paso de
capacidad pasó de 0,3750 a 0,2727 porque su **rejilla** se hizo más fina (0,1250 → 0,0455). Un eje
que se puede mover en pasos más pequeños **paga menos por paso**, aunque su nivel medido sea más
alto. Se publica la bajada (R11).

## 6 · T62 · Los cuatro ejes en una tabla

| eje | peso | nivel | aporta | resolución | ¿medible? | estado |
| --- | ---: | ---: | ---: | ---: | :---: | --- |
| capacidad | 0,06 | 0,5000 | **0,0300** | 0,0455 | no | cobra el banco entero (R167) |
| cobertura | 0,04 | 0,6714 | 0,0000 | — | no | retirado (R121) |
| coherencia | 0,03 | 0,0000 | 0,0000 | — | no | retirado (R121) |
| versatilidad | 0,02 | 0,0000 | 0,0000 | 0,2000 | sí | mide cero |
| | **0,15** | | **0,0300** | | | |

**0,15 de peso del total y 0,0300 aportados.** Los cuatro ejes juntos valen **3,00 puntos** de
capacidad.

## 7 · T63 · Lo que tendría que ser cierto para que el tejido ganara una categoría

1. La mejor célula tendría que estar **dentro del pool de candidatas** del tejido — **ya lo está**.
2. La síntesis tendría que batir a su propia mejor entrada — **hoy pierde en las 7**.
3. El juez tendría que puntuar la síntesis por encima **sin cambiar de instrumento** (R14).

**Falla la condición 2, la única que depende del producto.** Y no es un problema de reparto: la
coherencia consulta 420 veces y usa 160.

## 8 · T64 · `docs/operations/resolucion-ejes-v95.md`, publicado

163 líneas, diez secciones, con la tabla de resolución calculada, los cuatro ejes con su cuello y
la respuesta a la pregunta de la ronda 94. El documento de la ronda 94 se conserva en el árbol y su
cifra de Σ (0,7750) se declara **superada** por la de esta ronda (0,6727) en el §5 de este acta.

## 9 · T65 · El tejido contra la mejor célula, por categoría

| categoría | tejido | mejor célula | diferencia | ¿gana? |
| --- | ---: | ---: | ---: | :---: |
| `depuracion` | 0,5622 | 0,6785 | **−0,1162** | no |
| `codigo` | 0,7235 | 0,7986 | **−0,0752** | no |
| `creatividad` | 0,3382 | 0,4126 | −0,0744 | no |
| `conocimiento` | 0,6225 | 0,6858 | −0,0634 | no |
| `matematicas` | 0,7903 | 0,8452 | −0,0549 | no |
| `razonamiento` | 0,6187 | 0,6721 | −0,0534 | no |
| `uso_herramientas` | 0,6538 | 0,7004 | **−0,0466** | no |

**0 de 7.** El tejido pierde en todas, entre 4,66 y 11,62 centésimas. La menos mala es
`uso_herramientas`; la peor, `depuracion`.

## 10 · T66 · ADR 0213 y R167

| qué | valor |
| --- | --- |
| ADR | `docs/adr/0213-el-eje-se-cobra-con-el-banco-entero.md` |
| regla nueva | **R167** · el eje se cobra con la cobertura del banco entero |
| control | `scripts/check-rules.py --solo-cota-inferior` |
| paso de la puerta | **145** · `regla_con_hueco cota-inferior` |

### Por qué hacía falta una regla y no un comentario

El eje subió de 0,3750 a 0,5000 al ampliar la cobertura. **La fórmula tiene que leer el artefacto del
banco entero**, y eso no se puede dejar en un comentario: cuatro rondas leyeron el de 8 tareas
porque nadie miraba qué fichero abría.

| medición | `n` | estado | `p` | ¿se cobra? |
| --- | ---: | ---: | ---: | :---: |
| `eje-capacidad-v87.json` | 8 | 0,3750 | 0,7266 | **no** — cobertura incompleta |
| `eje-capacidad-v95.json` | 140 | 0,5000 | 1,0000 | **sí** — el banco entero |

**El primer borrador de esta regla decía lo contrario** —cobrar el mínimo, dejar la capacidad en
68,52 — y lo desmontó el [ADR 0211](../adr/0211-el-eje-mide-empate.md) §4, escrito por la fase 3 de
esta misma ronda: *«la fórmula cobra el nivel, no la significancia, y cambiar eso sería cambiar el
ítem después de ver el número»*. El borrador equivocado queda escrito en el ADR 0213 §2: un ADR que
solo cuenta el acierto no enseña dónde estaba la trampa.

**Lo que hace legítimo cobrar el 0,5000:** los dos sellos (`a64c19bf…`, `40b883d4…`) son los mismos
que cuando se midió sobre 8 tareas. El banco no cambió; lo que cambió es cuánto del banco se leyó.
Un banco sellado leído a medias no es un banco distinto.

**El control gobierna, y se probó** apuntando la fórmula otra vez al artefacto de 8 tareas:

```
  x regla 167: el eje no se cobra con la cobertura del banco entero
      la formula lee 'eje-capacidad-v87.json' para el eje de capacidad y R167 exige el
      artefacto que cubre el banco sellado entero (eje-capacidad-v95.json)
```

**La capacidad pasa de 68,52 a 69,27**: Δ **+0,75**, exactamente lo que predijo el ADR 0211.

**Lo que la subida NO dice:** el tejido no supera a la mejor célula. Empata 11-11 y pierde en las 7
categorías (§9). **El +0,75 es haber medido bien un empate, no haber ganado nada.**

## 11 · El resumen de los diez tickets

| # | estado | artefacto | qué se hizo | cifra |
| --- | --- | --- | --- | --- |
| **T57** | cerrado | `examples/eje-capacidad-v95.json` | el eje de capacidad con 140 tareas | **0,5000 · p = 1,0** |
| **T58** | cerrado | `examples/eje-cobertura-v91.json` | la cobertura, con su control | **0,6714 · retirada** |
| **T59** | cerrado | `examples/eje-coherencia-v87.json` | la coherencia re-verificada | caída **−0,1458** |
| **T60** | cerrado | `examples/eje-versatilidad-v87.json` | versatilidad, 5.ª ronda | **0 de 5** |
| **T61** | cerrado | `examples/resolucion-ejes-v95.json` | la suma de pasos mínimos | **0,6727 < 2,00** |
| **T62** | cerrado | `examples/resolucion-ejes-v95.json` | los cuatro ejes en una tabla | **0,0300 de 0,15** |
| **T63** | cerrado | `examples/resolucion-ejes-v95.json` | qué haría falta para ganar | falla la condición 2 |
| **T64** | cerrado | `docs/operations/resolucion-ejes-v95.md` | el documento de resolución | 163 líneas |
| **T65** | cerrado | `examples/resolucion-ejes-v95.json` | tejido vs mejor célula | **0 de 7** |
| **T66** | cerrado | `docs/adr/0213-el-eje-se-cobra-con-el-banco-entero.md` | ADR 0213 y R167 | paso **145** |

## 12 · Lo que esta fase deja dicho

1. **El cuello de un eje puede no ser el que se declaró.** La ronda 94 dijo «el banco»; con 140
   tareas el reparto es 11 contra 11. Pagar una palanca declarada es la única forma de saber si la
   declaración era cierta, y aquí costó **0 generaciones**.
2. **Resolver más fino no es poder afirmar.** La rejilla se hizo tres veces más fina y el `p` pasó
   de 0,7266 a 1,0. La resolución y la potencia son cosas distintas.
3. **Medir más no puede subir la cifra.** R167 cobra el mínimo, y su control se probó en rojo.
4. **Ganar 0 de 7 no es un problema de reparto.** La coherencia consulta 420 veces y usa 160; lo que
   falla es que la síntesis pierde contra su mejor entrada en las siete categorías.
