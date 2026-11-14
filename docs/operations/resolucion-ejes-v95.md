# La resolución de los cuatro ejes · ronda 95

> Tickets T57–T66 del prompt 95. **R126**: cada eje declara su resolución y no se afirma nada por
> debajo. **R78**: la inteligencia del tejido se mide en cuatro ejes, no en uno. **R167**: el eje se
> cobra con la cobertura del **banco entero**. **0 generaciones**: todo sale de artefactos que ya
> estaban en disco.

## 1 · La tabla de resolución, calculada y no copiada

Prueba binomial exacta de **dos colas** con `p = 0,5`. Se toma **la cola más corta** y se dobla:

| `n` | hace falta | `p` en ese punto |
| ---: | ---: | ---: |
| 8 | **8 de 8** | 0,007812 |
| 14 | **12 de 14** | 0,012939 |
| 28 | **20 de 28** | 0,035698 |
| 61 | **39 de 61** | 0,039617 |
| 140 | **83 de 140** | 0,034236 |

Comando: `python scripts/resolucion-ejes-v95.py`

## 2 · La pregunta que la ronda 94 dejó abierta, y su respuesta

La ronda 94 cerró con esta frase, escrita como `propuesta_con_ADR`:

> «el cuello es **el banco**: 8 tareas emparejadas, y con 8 solo 8 de 8 da `p < 0,05`»
> «con 140 tareas el eje se vuelve medible; precio: **140 generaciones**»

**La ronda 95 pagó ese precio a coste 0** —las 840 filas de `emergence-raw-v2.json` ya cubrían los
dos bancos ciegos enteros, lo que faltaba era cobertura de la muestra, no dato nuevo— y la respuesta
**invierte la conclusión**:

| | ronda 94 | ronda 95 |
| --- | ---: | ---: |
| tareas | 8 | **140** |
| solo tejido | 3 | **11** |
| solo router | 5 | **11** |
| estado | 0,3750 | **0,5000** |
| `p` | 0,7266 | **1,0000** |
| ¿medible? | no | **no** |

**El cuello no era el banco.** Con 140 tareas la prueba sigue sin poder afirmar nada: para `p < 0,05`
harían falta **83 de 140** y hay **11**. El eje empató a 11 contra 11, que es el reparto más
compatible con el azar que existe.

## 3 · Los cuatro ejes, con su nivel y su resolución

| eje | ítem | nivel | ¿medible? | resolución declarada | cuello |
| --- | --- | ---: | :---: | --- | --- |
| **capacidad** | `capacidad_solo_tejido` | **0,5000** | **no** | **0,0455** (1 discordante de 22) | la prueba: 83 de 140 para `p < 0,05`, y hay 11 |
| **cobertura** | `cobertura_coste` | 0,6714 | **no** | — | su control: la curva premia acertar menos (R121) |
| **coherencia** | `coherencia` | 0,0000 | **no** | — | su control: «efecto real (negativo)» (R121) |
| **versatilidad** | `versatilidad` | **0,0000** | sí | **0,2000** (1 de 5) | la calidad del pool, no la coordinación |

**La resolución del eje de capacidad mejora** (de 0,1250 a 0,0455: la rejilla es tres veces más
fina, porque hay 22 discordantes en vez de 8) **y el eje sigue sin poder afirmar nada**. Resolver
más fino no es poder afirmar: son dos cosas distintas y la ronda 95 las separa por primera vez.

## 4 · R167 · El eje se cobra con la cobertura del banco entero

El eje subió de 0,3750 a 0,5000 al ampliar la cobertura. **Se cobra el 0,5000**, y la razón está en
el [ADR 0211](../adr/0211-el-eje-mide-empate.md) §4: **la fórmula cobra el nivel, no la
significancia**, y cobrar el mínimo sería cambiar el ítem después de ver el número.

| medición | `n` | estado | `p` | ¿se cobra? |
| --- | ---: | ---: | ---: | :---: |
| `eje-capacidad-v87.json` | 8 | 0,3750 | 0,7266 | **no** — cobertura incompleta |
| `eje-capacidad-v95.json` | 140 | 0,5000 | 1,0000 | **sí** — el banco entero |

**Lo que hace legítimo cobrarlo:** los dos sellos (`a64c19bf…`, `40b883d4…`) son **los mismos** que
cuando se midió sobre 8 tareas. El banco no cambió; lo que cambió es cuánto del banco se leyó. Un
banco sellado leído a medias no es un banco distinto: es un banco sin terminar de medir.

$$\Delta = (0{,}5000 - 0{,}3750) \times 0{,}06 \times 100 = \mathbf{+0{,}75} \qquad 68{,}52 \to \mathbf{69{,}27}$$

**El primer borrador de esta regla decía lo contrario** —cobrar el mínimo y dejar 68,52— y se
conserva escrito en el ADR 0213 §2: habría cobrado la cifra de una octava parte del banco por miedo
a que la cifra subiera, que es el error de la ronda 87 en la dirección opuesta.

El control está en `scripts/check-rules.py::_cota_inferior_del_eje()` y **gobierna**: apuntando la
fórmula otra vez al artefacto de 8 tareas, la puerta se pone roja con

```
  x regla 167: el eje no se cobra con la cobertura del banco entero
      la formula lee 'eje-capacidad-v87.json' para el eje de capacidad y R167 exige el
      artefacto que cubre el banco sellado entero (eje-capacidad-v95.json)
```

## 5 · Cuánto paga un paso mínimo en cada eje

| eje | peso | resolución | **paso en puntos** |
| --- | ---: | ---: | ---: |
| capacidad | 0,06 | 0,0455 | **0,2727** |
| cobertura | 0,04 | retirado | **0,0000** |
| coherencia | 0,03 | retirado | **0,0000** |
| versatilidad | 0,02 | 0,2000 | **0,4000** |
| | | **suma** | **0,6727** |

$$\sum \text{pasos mínimos} = 0{,}6727 \;<\; 2{,}00 = R38$$

**Un paso mínimo en cada eje no paga un minor.** Harían falta **2,97 pasos en cada eje** —casi tres
rondas de trabajo en los cuatro frentes a la vez— para llegar a `+2,00`.

**Y la suma baja respecto de la ronda 94** (0,7750 → 0,6727). No es un retroceso: el paso de
capacidad pasó de 0,3750 a 0,2727 porque su **rejilla** se hizo más fina (0,1250 → 0,0455). Un eje
que se puede mover en pasos más pequeños paga menos por paso, aunque su nivel sea más alto. **El
peso no cambia; cambia lo que cuesta moverse dentro del eje.**

## 6 · El tejido contra la mejor célula, por categoría (T65)

Medido sobre las 140 tareas del banco canónico, con el mismo juez y el mismo volcado:

| categoría | tejido | mejor célula | diferencia | ¿gana? |
| --- | ---: | ---: | ---: | :---: |
| `depuracion` | 0,5622 | 0,6785 | **−0,1162** | no |
| `codigo` | 0,7235 | 0,7986 | **−0,0752** | no |
| `creatividad` | 0,3382 | 0,4126 | −0,0744 | no |
| `conocimiento` | 0,6225 | 0,6858 | −0,0634 | no |
| `matematicas` | 0,7903 | 0,8452 | −0,0549 | no |
| `razonamiento` | 0,6187 | 0,6721 | −0,0534 | no |
| `uso_herramientas` | 0,6538 | 0,7004 | **−0,0466** | no |

**El tejido pierde en las siete,** entre 4,66 y 11,62 centésimas. La menos mala es
`uso_herramientas` y la peor `depuracion`.

## 7 · Lo que tendría que ser cierto para que el tejido ganara una categoría (T63)

1. La mejor célula tendría que estar **dentro del pool de candidatas** del tejido — **ya lo está**.
2. La síntesis tendría que batir a su propia mejor entrada — **hoy pierde en las 7**.
3. El juez tendría que puntuar la síntesis por encima sin **cambiar de instrumento** (R14).

**No se cumple la condición 2, que es la única que depende del producto.** Y no es un problema de
coordinación: la coherencia usa **160 de 420** consultas, o sea que el tejido consulta de sobra. El
cuello es que **la síntesis de dos respuestas buenas sale peor que la mejor de las dos**, y eso es
una propiedad del modelo agregador, no del reparto.

## 8 · Los cuatro ejes en una tabla (T62)

| eje | peso | nivel | aporta | resolución | ¿medible? | estado |
| --- | ---: | ---: | ---: | ---: | :---: | --- |
| capacidad | 0,06 | 0,5000 | **0,0300** | 0,0455 | no | **cobra el banco entero** (R167) |
| cobertura | 0,04 | 0,6714 | **0,0000** | — | no | retirado (R121) |
| coherencia | 0,03 | 0,0000 | **0,0000** | — | no | retirado (R121) |
| versatilidad | 0,02 | 0,0000 | **0,0000** | 0,2000 | sí | mide cero |
| | **0,15** | | **0,0300** | | | |

**0,15 de peso del total y solo 0,0300 aportados.** Los cuatro ejes juntos valen **3,00 puntos** de
capacidad, y dos de ellos están retirados por su propio control.

## 9 · Lo que esta fase deja dicho

1. **El cuello de un eje puede no ser el que se declaró.** La ronda 94 dijo «el banco»; con 140
   tareas el reparto es 11 contra 11. Pagar una palanca declarada es la única forma de saber si la
   declaración era cierta, y aquí costó **0 generaciones**.
2. **Resolver más fino no es poder afirmar.** La rejilla del eje de capacidad se hizo tres veces más
   fina y su `p` pasó de 0,7266 a 1,0: el eje empató. La resolución y la potencia son ejes distintos.
3. **Un banco leído a medias no es un banco distinto.** R167 cobra la cobertura entera porque los
dos sellos no cambiaron. Cobrar el mínimo habría dejado 68,52 por una medición que no era la del
banco.
4. **Ganar 0 de 7 categorías no es un problema de reparto.** La coherencia consulta 160 de 420
   veces; lo que falla es que la síntesis pierde contra su mejor entrada.

## 10 · El comando

```bash
python scripts/resolucion-ejes-v95.py                      # los cuatro ejes y su resolución
python scripts/check-rules.py --solo-cota-inferior         # R167 en verde
python scripts/compute-capacity.py                         # cobra 0,5000, capacidad 69.27
```
