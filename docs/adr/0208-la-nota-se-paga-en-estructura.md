# ADR 0208 · La nota se paga en estructura, y el 73,7 % del gasto vive en dos categorías

- **Estado**: aceptado
- **Fecha**: 2026-11-13
- **Ronda**: 95
- **Reglas**: R134 (el cuello con su tabla), R142 (el instrumento mide la configuración del
  producto), R143 (la verbosidad es una palanca con control), R144 (un ítem invertido sale),
  R158 (una conclusión sobre instrumento defectuoso se reabre con su precio), R163, R164, R165,
  R166 (nuevas)
- **Enmienda a**: ninguna. **Corrige** una cifra de
  [`resolucion-ejes-v94.md`](../operations/resolucion-ejes-v94.md) §3 (peso de
  `capacidad_solo_tejido`) con errata al lado, no reescrita (R123), en
  [`desacuerdo-p95.md`](../operations/desacuerdo-p95.md).

## Contexto

La ronda 94 cerró en **68,52** y emitió parche. Las tres bajadas fueron instrumentos que dejaron de
mentir, no un empeoramiento del producto. Eso deja el tablero en un estado nuevo y hay que leerlo
entero antes de atacar nada: **ningún ítem individual paga el minor** (ADR 0206 §Decisión), y los
dos mayores con instrumento válido son `calidad_del_banco` (**margen 1,9672**) y `tokens_por_tarea`
(**margen 1,8590**). **Los dos miden lo mismo: cómo escribe el tejido.** De ahí la tesis.

## Decisión

### 1 · Qué se publica hoy

| componente | valor medido | ¿se aplica? |
| --- | ---: | --- |
| `correccion` | **0,6056** | sí |
| `razonamiento` | **0,4108** | sí |
| `calibracion` | `None` | **no: su peso se reparte 0,4/0,8** |
| **nota efectiva** | **0,5082** | `0,5 × 0,6056 + 0,5 × 0,4108` |
| tokens por tarea | **39,44** contra meta 15 → estado **0,3803** | sí |
| latencia p50 | **940,4 ms** contra meta 1 430 → estado **1,0000** | saturado |

**La nota se publica con una fórmula que nadie publica.** Quien lea los tres componentes con los
pesos de R84 (0,4 / 0,4 / 0,2) **no cuadra la cuenta**, porque el 0,2 de la calibración se reparte
entre los otros dos y la nota queda en `(corrección + razonamiento)/2`. El reparto está declarado en
el código y es correcto; lo que falta es que **viaje con la cifra**. Eso es R165.

### 2 · Qué se paga en estructura y qué en prosa

El banco canónico gasta **5 521 tokens** en 140 tareas, y **no están repartidos**:

| categoría | n | nota | acierto | tokens/tarea | tokens totales | nota por token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `codigo` | 20 | 0,6465 | 0,40 | **91,35** | 1 827,0 | 0,00708 |
| `depuracion` | 20 | 0,6415 | 0,40 | **112,00** | 2 240,0 | 0,00573 |
| `matematicas` | 20 | **0,7122** | **0,90** | **14,20** | 284,0 | **0,05016** |
| `razonamiento` | 20 | 0,4546 | 0,30 | 7,95 | 159,0 | 0,05718 |
| `conocimiento` | 20 | 0,4475 | 0,15 | 12,85 | 257,0 | 0,03482 |
| `uso_herramientas` | 20 | 0,4359 | 0,30 | 22,45 | 449,0 | 0,01942 |
| `creatividad` | 20 | 0,2190 | 0,00 | 15,25 | 305,0 | 0,01436 |
| **total** | **140** | **0,5082** | **0,35** | **39,44** | **5 521,0** | — |

$$\underbrace{20 \times 91{,}35}_{1\,827{,}0} + \underbrace{20 \times 112{,}00}_{2\,240{,}0} = 4\,067{,}0 = \mathbf{73{,}66\,\%}\ \text{del gasto en}\ \mathbf{28{,}6\,\%}\ \text{de las tareas}$$

**`matematicas` saca 0,7122 con 14,20 tokens; `depuracion` saca 0,6415 con 112,00.** La ratio de
nota por token es **8,76×** a favor de la barata. **El token marginal no compra nota; el formato
sí**, y un formato único está mal calibrado para seis de las siete categorías.

**Y la instrucción del producto lo empeora en la dirección que se mide:** «Responde de forma breve y
directa» compra `correccion` **+0,0544** y **vende `razonamiento` −0,2469**. La nota cae 0,0962. El
brazo sin instrucción es incomparable (trunca el **85,71 %**, R156), así que **el punto medio —
brevedad con estructura— no se ha probado nunca.** Es el hueco que ordena la ronda.

### 3 · Cuánto vale el hueco, con la aritmética ejecutada

El estado de `tokens_por_tarea` es `meta / real = 15 / 39,44 = 0,3803`. Cortar en las dos
categorías caras:

$$\text{media nueva} = \frac{5\,521{,}6 - k \cdot 4\,067{,}0}{140} \qquad \Delta\text{puntos} = \left(\frac{15}{\text{media}} - 0{,}3803\right) \times 0{,}03 \times 100$$

| corte en `codigo` + `depuracion` | tokens ahorrados | media | estado | **Δ puntos** |
| ---: | ---: | ---: | ---: | ---: |
| 0 % (hoy) | 0 | 39,44 | 0,3803 | — |
| 35 % | 1 423,5 | 29,27 | 0,5125 | **+0,397** |
| 50 % | 2 033,5 | 24,91 | 0,6022 | **+0,666** |
| 70 % | 2 846,9 | 19,10 | 0,7853 | **+1,215** |

**Y el mismo movimiento mueve `calidad_del_banco`**, con signo desconocido:

$$\Delta\text{calidad} = \Delta\text{nota} \times 0{,}04 \times 100 \;\Rightarrow\; \begin{cases} -0{,}16 & \text{si la nota cae } 0{,}04 \\ +0{,}20 & \text{si sube } 0{,}05 \end{cases}$$

$$\text{neto} = (+0{,}397 \ldots +1{,}215) + (-0{,}16 \ldots +0{,}20) = \mathbf{+0{,}24 \ldots +1{,}42}$$

**El neto se mide sobre el banco entero y con su signo (R164), no sobre la categoría.** La ronda 94
cableó cero de una palanca que subía `codigo` **+0,1563** porque su neto era **−0,002111**; esta
ronda no repite esa decisión sin regla que la obligue.

### 4 · Qué cambia

1. **El cuello que se ataca es el formato, no el token.** Las cinco categorías baratas ya están
   entre 7,95 y 22,45 tokens: no hay nada que cortar ahí. **El 73,7 % está en dos categorías.**
2. **Se prueban tres formatos** (`breve-estructurado`, `solo-resultado`, `codigo-sin-prosa`), con
   **el mismo tope y la misma plantilla**: solo cambia la instrucción. Es un cuarto parámetro del
   contrato y se declara como extensión de R154.
3. **Se mide el eje de capacidad de una vez** con las 140 generaciones que la ronda 94 declaró y no
   gastó. Es la quinta ronda con «no medible»: R166 impide publicar la excusa como un límite.
4. **La nota publica su fórmula efectiva** y el precio de la calibración ausente (R165).
5. **La latencia publica su cola** (p95 por categoría) aunque el ítem cobre el p50 (R163): `codigo`
   corre a 4 270 ms y `depuracion` a 5 294, entre **3,0 y 3,7 veces la meta**, y eso no lo dice
   ningún documento.

## Consecuencias

- **El techo de las tres rutas de software es ~70,9 con el prompt y 71,571 con el árbol.** Con el
  peso real de `capacidad_solo_tejido` (**0,06**, no 0,03) el mejor caso **sí cruza** 70,92, con
  **+0,65** de margen, y exige las cuatro rutas en su borde superior **a la vez**. El escenario
  realista sigue siendo **69,5 – 70,2 y sin minor**. Se dice al abrir.
- **La única palanca medida que cruza 70,92 sola es comprar dos nodos** (`+3,3333` → 71,85) y **no**
  satisface la condición A del ADR 0061 (**80 %**; faltarían 11,48). **No se compra**; la decisión
  queda servida al titular con el número.
- **Dos de siete categorías no pueden aprobar ni con la respuesta de oro** (`creatividad` y
  `depuracion`, techo **0,6000** contra umbral **0,70**), y el mismo artefacto publica `depuracion`
  como **cubierta** con 8 correctas: **una de las dos cifras es falsa** y la fase 2 la diagnostica.
  **No se toca el juez** (R111: 92,02 %, 0 falsos positivos) salvo que el diagnóstico lo exija, y
  entonces es `propuesta_con_ADR`.
- **Qué se reabre si P3 o P4 se falsan (R158).** Si **P3** falla (el formato cuesta > 0,08 de nota),
  la nota de esas dos categorías **es de prosa y no de contenido**, y con ella se reabre la lectura
  de `calidad_del_banco`: su margen de 1,9672 no sería alcanzable escribiendo mejor, sino
  escribiendo más. Si **P4** falla (`razonamiento` no sube con estructura), **el juez no premia
  estructura y lo que premia es longitud** — el defecto del `MockEvaluator` de la ronda 56 con otro
  nombre — y se reabre la validez de `razonamiento` como componente, con su precio.
- **R166 se aplica a esta ronda.** Declarado **440**; al cerrar se publican declarado y ejecutado
  por fase, y si `ejecutado / declarado < 0,90` el cierre por presupuesto es **rojo**.
