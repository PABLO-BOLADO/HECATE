# El techo estructural de cada umbral, con la aritmética

> **T2 del prompt 74 · Regla 46.** Un umbral no se declara imposible porque se falle: se declara
> imposible cuando el cociente entre lo que exige y lo que el rig puede dar **no se cierra con ningún
> cambio de software**. Este documento publica ese cociente con su cuenta al lado.
>
> **Comando**: `python scripts/threshold-ceilings.py`
> **Registro**: `examples/threshold-ceilings.json`
> **Calentado**: sí — 2 tareas + 8 tokens descartados antes de medir (R47).

## 1 · La tabla

| umbral | exigido | techo medido | cociente | tipo de techo | ¿renegociable? |
| --- | ---: | ---: | ---: | --- | --- |
| `e2e_100_ms` | 800 ms | **9 350 ms** | 11,69× | **físico** | sí, a 11 000 ms |
| `e2e_500_ms` | 3 000 ms | **46 750 ms** | 15,58× | **físico** | sí, a 56 000 ms |
| `ttft_ms` | 150 ms | 211,7 ms | 1,41× | alcanzable | **no**: 61,7 ms de margen |
| `rto_ms` | 2 000 ms | 2 288,4 ms | 1,14× | construcción | sí, a 3 000 ms |
| `cascada_tokens` | 15 tok | **20,8 tok** | 1,39× | construcción | sí, a 25,0 tok |
| `delta_i_2_1` | +0,05 | 0,0213 | 0,43× | empírico | sí, a +0,02 |
| `delta_i_3_2` | +0,03 | 0,0034 | 0,11× | empírico | sí, a +0,005 |

**Seis de siete se declaran imposibles.** El cociente se lee como «techo ÷ exigido»: por encima de 1
el rig **puede** llegar; por debajo de 1, no.

`e2e_500` se añadió al cálculo **después** de comprobar que estaba igual de imposible y no tenía
fila: un umbral imposible sin fila es un umbral sin dueño, y nadie estaba obligado a nombrarlo en
ningún ADR. Su cociente es además el mayor de la tabla, 15,58×.

## 2 · El motor, que es el denominador de casi todo

| | medido | de dónde |
| --- | ---: | --- |
| ms por token de decode | **93,50 ms** | `api-latency.json` → `caso_real.ms_por_token` |
| tokens por segundo de decode puro | **10,70 t/s** | `1000 / 93,50` |
| tokens de la tarea media | 20,2 | `caso_real.tokens_medio` |
| overhead propio de HECATE | **45,67 ms** | suma de las cuatro capas |
| calentamiento | sí | 2 tareas + 8 tokens descartados |

**10,70 t/s es el techo físico del rig con este modelo.** Todo lo que exija más velocidad que eso no
se consigue optimizando el envoltorio: exige otro modelo u otro hardware.

## 3 · Cada fila, con su cuenta

### 3.1 · `e2e_100 < 800 ms` — **físico, 11,69×**

```
suelo físico = 100 tokens × 93,50 ms/token = 9 350 ms   (con overhead CERO)
el umbral exige 100 tokens en 800 ms               =   125 tok/s
el rig decodifica                                           10,7 tok/s
                                                     ─────────────
                                                     ×11,7
```

**No es que falte optimizar: es que el suelo del rig, con overhead cero, ya es 11,7 veces el
umbral.** Ninguna bandera del motor multiplica la velocidad de decode por doce.

### 3.1 bis · `e2e_500 < 3 000 ms` — **físico, 15,58×**

```
suelo físico = 500 tokens × 93,50 ms/token = 46 750 ms   (con overhead CERO)
el umbral exige 500 tokens en 3 000 ms             =  166,7 tok/s
el rig decodifica                                         10,7 tok/s
                                                   ─────────────
                                                   ×15,6
```

**El mismo defecto que `e2e_100`, con el listón un orden de magnitud más arriba y el cociente
mayor.** Este umbral llevaba desde la `v4.0` sin cumplirse y sin fila en ninguna tabla: se declaraba
imposible de palabra, que es la forma más cómoda de no renegociarlo.

### 3.2 · `ttft < 150 ms` — **alcanzable, 1,41×**

```
ttft medido                        211,7 ms
umbral                             150,0 ms
                                  ─────────
faltan                              61,7 ms
overhead propio de HECATE           45,7 ms
```

**Y aquí está el dato incómodo:** si HECATE bajara su overhead a **cero**, el `ttft` seguiría en
**166 ms**. El margen no está en el envoltorio: está en el prefill del motor. Es la única fila de las
siete donde un cambio de software puede mover la aguja, y aun así solo vale 45 ms de los 61,7 que
faltan.

### 3.3 · `rto < 2 000 ms` — **construcción, 1,14×**

```
RTO medido (dos procesos, misma máquina)   2 288,4 ms
umbral                                     2 000,0 ms
                                          ───────────
exceso                                       288,4 ms
```

Al morir el primario hay que liberar **2 GB de pesos** y recargarlos en el secundario. Con dos
equipos el secundario ya estaría caliente y el `RTO` sería menor — pero eso **no se puede medir en
esta máquina**, y la Regla 15 prohíbe presentarlo como si se hubiera medido.

### 3.4 · `cascada ≤ 15 tokens con nota 0,599` — **construcción, 1,39×**

```
tokens mínimos para nota 0,599    20,8
tokens mínimos para nota 0,60     20,8
umbral                            15,0
                                 ─────
                                 ×1,39
```

**Y aquí hay una corrección a la propuesta del enunciado.** El prompt 74 proponía renegociar a
**≤20,5 tokens con 0,60**. La curva medida dice que 0,60 exige **20,8 tokens**, así que **20,5 tampoco
se alcanza**. El umbral honesto es **25,0 tokens** (20,8 × 1,20 de margen), o **21,0** si se acepta
un margen de solo el 1 %.

La causa está escrita en el propio test y conviene leerla dos veces: `coste_de_la_cascada` **suma todos
los intentos**, así que verificar aunque sea **una** tarea pone los tokens por encima de los de la
constante.

### 3.5 · `I(2) − I(1) > 0,05` y `I(3) − I(2) > 0,03` — **empírico, 0,43× y 0,11×**

```
I(1) = 0,6438    I(2) = 0,6651    I(3) = 0,6685
I(2) − I(1) = +0,0213      umbral 0,05   →  se consiguió el 43 %
I(3) − I(2) = +0,0034      umbral 0,03   →  se consiguió el 11 %
```

La tercera célula aporta el **16 %** de lo que aportó la segunda. El escalado se agota.

## 4 · Un conflicto entre dos instrumentos, encontrado al comprobar el techo

La ronda anterior publicó «el margen oráculo es 0,0509, luego el techo de `I` es 0,0509 × 0,40 =
0,0204». Al ir a verificarlo con los ficheros, **ese 0,0509 no se reproduce**:

| fuente | concepto | valor |
| --- | --- | ---: |
| `emergence-rescored.json` | `nota_media_del_oraculo` | **0,6154** |
| `intelligence-scaling.json` | `acierto` con N = 2 | **0,6400** |

El segundo es **mayor que el oráculo del primero**, que es imposible si midieran lo mismo. Son dos
instrumentos con dos jueces y dos configuraciones distintas del banco.

**Por eso el techo de `I` se declara empírico y no aritmético.** Es más débil que una demostración y
es cierto, que es lo que la Regla 15 pide. Inventar el cociente que la ronda anterior publicó habría
sido el mismo defecto que este prompt corrige, con otra ropa.

**Queda como deuda declarada:** unificar los dos instrumentos de inteligencia. No entra en esta ronda
porque no mueve ninguno de los 48 tickets, pero está escrito para que no se pierda.

## 5 · Lo que este documento **no** hace

- No baja ningún umbral: propone el nuevo y el [ADR 0066](../adr/0066-thresholds-renegotiated.md) lo
  fija.
- No declara imposible `ttft`: es la única de las siete con margen real.
- No dice que el sistema sea lento por culpa de HECATE: el 78 % del `ttft` es prefill del motor
  (166 ms de 211,7).

> **Nota sobre la numeración.** El enunciado llama `0065` a la renegociación de umbrales, pero el
> `0065` lo ocupa el [ADR de la R38](../adr/0065-r38-met-v410.md) de la ronda anterior. Los cinco ADR
> de esta ronda van del **0066 al 0070**, y el desplazamiento está declarado en el índice.
