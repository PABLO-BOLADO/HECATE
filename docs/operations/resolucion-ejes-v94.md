# La resolución de los cuatro ejes · ronda 94

> Tickets T72, T73 y T74 del prompt 94. **R126**: cada eje declara su resolución y no se afirma nada
> por debajo. **R78**: la inteligencia del tejido se mide en cuatro ejes, no en uno.

## 1 · La tabla de resolución, calculada y no copiada

Prueba binomial exacta de **dos colas** con `p = 0,5`. Se toma **la cola más corta** y se dobla:

| `n` | hace falta | `p` en ese punto |
| ---: | ---: | ---: |
| 8 | **8 de 8** | 0,007812 |
| 14 | **12 de 14** | 0,012939 |
| 28 | **20 de 28** | 0,035698 |
| 61 | **39 de 61** | 0,039617 |
| 140 | **83 de 140** | 0,034236 |

**El prompt de la ronda traía «6 de 8, 10 de 14, 20 de 28» como candidatos**, y ejecutados solo el
tercero alcanza `p < 0,05`:

| escenario | `p` ejecutado | ¿`< 0,05`? |
| --- | ---: | :---: |
| 6 de 8 | **0,2891** | **no** |
| 10 de 14 | **0,1796** | **no** |
| 20 de 28 | **0,0357** | **sí** |

**No es un desacuerdo con el prompt: es su respuesta.** El prompt preguntaba «cuántos discordantes
harían falta» para esos tres escenarios, y la respuesta es **8, 12 y 20**. Copiar los números del
prompt como si ya cumplieran habría publicado dos falsos positivos.

**Y hubo un error de cálculo en el primer intento, que se corrige aquí:** la primera versión sumaba
solo la cola inferior y daba `p = 1,0` para 6 de 8, o sea que **un acierto claro salía «no
significativo»**. Es el defecto de la tabla tecleada a mano del prompt 89 en dirección contraria.

## 2 · Los cuatro ejes, con su nivel y su resolución

| eje | ítem | nivel | ¿medible? | resolución | cuello |
| --- | --- | ---: | :---: | --- | --- |
| **capacidad** | `capacidad_solo_tejido` | **0,3750** | **no** | **0,1250** (1 de 8) | el banco: 8 tareas, y con 8 solo 8 de 8 da `p < 0,05` |
| **cobertura** | `cobertura_coste` | 0,4410 | **no** | — | su control: la curva premia acertar menos (R121) |
| **coherencia** | `coherencia` | — | **no** | — | su control: «efecto real (negativo)» (R121) |
| **versatilidad** | `versatilidad` | **0,0000** | sí | **0,2000** (1 de 5) | la calidad del pool, no la coordinación |

**El eje de capacidad tiene 3,75 puntos de margen y está dentro de la fórmula**, pero **3 de 8
discordantes dan `p = 0,7266`**: no se puede afirmar nada. Publicar «0,3750» sin esa frase sería
afirmar una cifra que el instrumento no distingue del azar (R126).

## 3 · Cuánto paga un paso mínimo en cada eje

| eje | peso | resolución | **paso en puntos** |
| --- | ---: | ---: | ---: |
| capacidad | 0,03 | 0,1250 | **0,3750** |
| cobertura | 0,04 | retirado | **0,0000** |
| coherencia | 0,03 | retirado | **0,0000** |
| versatilidad | 0,02 | 0,2000 | **0,4000** |
| | | **suma** | **0,7750** |

$$\sum \text{pasos mínimos} = 0{,}7750 \;<\; 2{,}00 = R38$$

**Un paso mínimo en cada eje no paga un minor, y ni siquiera dos pasos en cada uno lo pagarían**
(1,55). Hacen falta **más de cinco pasos** repartidos, o **un ítem que no sea un eje** — que es lo
que la ronda intentó y lo que la fase 8 acaba de desmontar (`tareas_compuestas_resueltas` tiene techo
**0,0656**).

**Dos de los cuatro ejes aportan 0 y su peso no se redistribuye** (R121). Es la decisión correcta y
tiene un precio explícito: **7,00 puntos de peso que no pueden puntuar**, y por eso la suma de pasos
mínimos es 0,775 y no 1,79 como en el [ADR 0157](../adr/0157-axis-resolution.md) de la ronda 91
—allí la cobertura aún no estaba retirada.

## 4 · ¿Sobre cuántas tareas se mide el eje? (T73)

| opción | tareas | resolución | precio | ¿se paga? |
| --- | ---: | --- | ---: | :---: |
| hoy (un banco ciego) | 8 | 0,1250 | **0** | — |
| los dos bancos ciegos | 140 | 1 de 140 | **140 generaciones** | **no** |

**No se paga, y se dice por qué:** el presupuesto de la ronda 94 (**438**) está gastado en las fases
4 y 7; **140 generaciones para un solo eje son una ronda entera** (R124, R157). Hacerlo a medias
—40 tareas— daría `p` entre 0,05 y 0,30, que es peor que no medir: produciría una cifra que parece
medida.

**Es un cambio de instrumento** y va declarado (R14). Queda como `propuesta_con_ADR` con su precio:

```bash
.venv/Scripts/python.exe scripts/measure-eje-v95.py --bancos ciego-1,ciego-2 --tareas 140
```

## 5 · Lo que Σ resoluciones dice del minor

| qué | valor |
| --- | ---: |
| Σ pasos mínimos | **0,7750** |
| R38 pide | **2,0000** |
| falta | **+1,2250** |
| capacidad hoy | **68,52** |
| objetivo | **70,92** |

**Un paso mínimo en cada eje no paga un minor** (R38, R126). Con la cifra de hoy faltan **+2,40**
para el objetivo, y el mayor techo individual del tablero son **1,9672** (`calidad_del_banco`):
**hacen falta dos ítems a la vez**, y ninguno de los dos es un eje retirado.

## 6 · El comando

```bash
.venv/Scripts/python.exe scripts/resolucion-ejes-v94.py
python scripts/check-rules.py --solo-capacidad-4ejes
python scripts/check-fase.py 8
```
