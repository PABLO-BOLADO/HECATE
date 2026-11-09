# Acta de la fase 1 · El tablero y la auditoría de la fuente (T11–T18)

- **Ronda**: 90
- **Fase**: 1 de 8
- **Tickets**: 8 (T11–T18), todos `cerrado`
- **Estimado**: 6 h · **Real**: 1,5 h

## Lo que se hizo

Saber **exactamente** qué alimenta cada ítem, con qué instrumento y con qué antigüedad, **antes de
tocar nada**. La fase no mide: audita. Y lo que encontró no es lo que el enunciado traía.

## Los artefactos, uno por uno

| ticket | estado | artefacto | qué es |
| --- | --- | --- | --- |
| **T11** · la auditoría de las 25 fuentes | `cerrado` | [`auditoria-fuentes-v90.md`](auditoria-fuentes-v90.md) | los 25, con instrumento, antigüedad y retirada |
| **T12** · el tablero por producto | `cerrado` | [`tablero-v90.md`](tablero-v90.md) | ordenado por margen × antigüedad, con la corrección al enunciado |
| **T13** · la cabecera, citada literal | `cerrado` | [`fuente-retirada-v90.md`](fuente-retirada-v90.md) | los dos campos que la delatan y sus dos fechas |
| **T14** · qué mide cada juez | `cerrado` | [`jueces-comparados-v90.md`](jueces-comparados-v90.md) | coseno contra tres componentes, con la cifra del loro |
| **T15** · el orden de los dos instrumentos | `cerrado` | [`orden-instrumentos-v90.md`](orden-instrumentos-v90.md) | las seis políticas y los dos puestos que cambian |
| **T16** · la confirmación con su comando | `cerrado` | [`confirmacion-fuente-retirada-v90.md`](confirmacion-fuente-retirada-v90.md) | la salida pegada de `--json` |
| **T17** · lo que NO está retirado | `cerrado` | [`fuentes-frescas-v90.md`](fuentes-frescas-v90.md) | los otros 18, y por qué cuatro no se atacan |
| **T18** · consolidar | `cerrado` | [`fase-1-closures-v90.md`](fase-1-closures-v90.md) | este acta |

**Documento de apoyo sin ticket propio** (evidencia de T11 y T12):
[`instrumento-y-r38-v90.md`](instrumento-y-r38-v90.md) — el hallazgo N4, que cambia cómo se puede
reclamar la subida. No lleva ticket porque R132 fija 78 y añadir uno rompería la cuenta; se cita como
evidencia.

## Los seis hallazgos de la fase

| # | hallazgo | cifra |
| --- | --- | --- |
| **H1** | `policies-ab-v39.json` declara el juez de una componente y tiempos «NO repetida» | 3 ítems · 0,13 de peso |
| **H2** | `intelligence-scaling.json` declara **el mismo juez** | +4 ítems → **0,25 de peso · +9,73 de margen** |
| **H3** | el pool de 2 acierta más y cuesta menos | 63 vs 60 · **3,93×** menos tokens |
| **N1** | la versatilidad 0,2000 de la ronda 89 **no está cableada** | el ítem aporta **0,00** donde el enunciado supone 0,40 |
| **N4** | `check-capacity-delta.py` **no separa el cambio de instrumento** | el control existe y no gobierna esta ronda |
| **N5** | **las cifras del loro del ADR 0033 no son del juez de embeddings** | son de `MockEvaluator`; el de embeddings dio **0 de 140** y `R²` **0,0372** |

**N5 se corrigió antes de publicar**, en el ADR 0174 y en el motivo de `retirada` del ítem. El detalle,
en [`jueces-comparados-v90.md`](jueces-comparados-v90.md): el juez de coseno fue el **mejor de los
cuatro** candidatos del ADR 0034 y por eso se adoptó en la ronda 57. La retirada sigue siendo correcta,
pero por otra razón —R84 pide tres componentes y el coseno tiene una—, y es precisamente lo que
justifica R137: **no estaba mal medido, estaba medido hace ocho rondas y nadie lo sabía.**

## Las dos correcciones al enunciado, publicadas

**Primera: el tercer puesto del tablero no es el mismo fichero.**

| | enunciado | medido | por qué |
| --- | --- | --- | --- |
| `tareas_compuestas_resueltas` | antigüedad **2** · producto 7,8 | antigüedad **12** · producto **46,6** | lee el artefacto de la **ronda 78**, no el de la 89 (**N2**) |

**Los dos primeros sí son el mismo fichero** (`latencia_p50` 117,0 y `calidad_del_banco` 57,5, los dos
de `policies-ab-v39.json`). La conclusión del enunciado —*«los tres primeros puestos eran el mismo
fichero»*— se sostiene **a medias**, y la mitad que falla es exactamente el defecto N2.

**Segunda: `llama-3.2-3b` pasa de segundo a primero, no de cuarto a primero.**

| | enunciado | medido |
| --- | --- | --- |
| puesto con embeddings | «cuarto» | **segundo** (0,4578) |
| puesto con 3 componentes | primero | **primero** (0,7270) |

La conclusión —*«el instrumento vigente puntúa más alto y mejor ordenado»*— se sostiene. Pero el salto
es de **2.º a 1.º**, y publicarlo como 4.º sería inflar el efecto con una cifra que no es.

## Lo que la fase NO ha movido

**La capacidad sigue en 68,92.** La fase 1 no toca ningún ítem: audita. Lo único que ha cambiado en
`compute-capacity.py` es que ahora **publica** la procedencia de cada uno.

## Y una lección que se repitió en esta misma fase

**La puerta tumbó los cuatro controles negativos de la métrica** con
`TypeError: Item.__init__() missing 1 required positional argument: 'procedencia'`. Hacer obligatoria
la procedencia rompió el helper `_con_estado` de `tests/python/test_capacity.py`, que construía un
`Item` a mano.

**El test hacía su trabajo**: avisaba de que un ítem ya no se puede construir sin decir de dónde sale.
Arreglado copiando la procedencia —es parte de la **identidad** de la medición— y verificado con la
suite completa: **915 passed**.

Costó una corrida de puerta de 7 minutos más el `preflight`. Se anota porque es el tipo de defecto que
solo aparece ejecutando: leer `Item` y `_con_estado` en el mismo diff no lo delata.

## La puerta volvió a tumbar la fase, y esta vez tenía razón el tablero

El push de la fase 1 (`f46fd74`) **falló en el paso 114**, con R135:

```
x regla 135: el tablero no esta ordenado por el producto
    los tres primeros puestos no citan el mismo fichero:
    `latencia_p50`; `calidad_del_banco`; `tareas_compuestas_resueltas`
```

El control exigía que los tres primeros puestos leyeran `policies-ab-v39.json`, porque eso decía el
§4.1 del prompt. **El tablero construido en T12 dice la verdad y el control decía la mentira**: el
tercer puesto lee el artefacto de la ronda 78, que es justamente el hallazgo **N2** de esta fase.

Se corrige **el control, no el tablero** ([ADR 0179](../../docs/adr/0179-control-corregido-por-su-artefacto.md)):

| | antes | ahora |
| --- | --- | --- |
| recalcula el orden por aritmética | no | **sí** |
| exige antigüedad mínima en la cabecera | no | **sí** (≥ 3) |
| cruza con `PROCEDENCIA` de `compute-capacity.py` | no | **sí** (2 de 3 con fuente retirada) |
| condiciones comprobadas | 4 | **7** |
| controles negativos | **0** | **2** |

Los criterios nuevos son **más estrictos**. Y aparece el defecto de fondo: la regla **nunca se había
ejercitado contra un caso malo**, porque cuando se escribió el tablero no existía y tomaba la rama
«artefacto ausente». El paso 114 llevaba desde la fase 0 diciendo «en verde» sobre nada.

`autoprueba-reglas-v90.py` pasa de **7 negativos** a **9 negativos y 7 positivos limpios**.

Es la tercera vez en dos rondas que aparece la misma forma —un control que existe y no gobierna— y la
primera en que el control **se lee** pero compara contra una frase del enunciado en vez de contra la
causa. Por eso el criterio 5 cruza el documento con `PROCEDENCIA`: no se puede satisfacer escribiendo
lo que uno quiere oír.
