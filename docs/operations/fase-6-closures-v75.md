# Fase 6 · validación — cierre de T42 a T47

> Ronda 75, tickets **T42** a **T47**. Cierra el **bloque 6** del
> [ADR 0075](../adr/0075-remaining-tickets-v75.md) §7, que lo declaraba `propuesta_con_ADR` con
> **S/M · 8 h** y la condición «los bloques 1–5 cerrados». Los bloques 1, 2 y 5 están cerrados
> ([fase 1](fase-1-closures-v75.md), [fase 2](fase-2-closures-v75.md),
> [fase 5](fase-5-closures-v75.md)); el 3 y el 4 se declaran en §7.

## 1 · Qué pedía el bloque, y qué se ha medido

| ticket | qué pedía | estado | artefacto |
| --- | --- | --- | --- |
| **T42** | A/B global **intercalado** | **cerrado** | `metrica_21_ab_intercalado_de_politicas` (§2) |
| **T43** | `metrica_30`, estabilidad del bandido | **cerrado** | `metrica_30_estabilidad_del_bandido` (§3) |
| **T44** | auditoría de huérfanos | **cerrado** | [`ticket-audit.md`](ticket-audit.md) (§4) |
| **T45** | delta de capacidad | **cerrado** | [`capacity-delta-v75.md`](capacity-delta-v75.md) (§5) |
| **T46** | el check de R51 sobre los 51 tickets | **cerrado** | `check-rules.py --solo-cierre` (§6) |
| **T47** | estimación de hardware revisada (R56) | **cerrado** | [`hardware-estimate.md`](hardware-estimate.md) (§7) |

## 2 · T42 · el A/B intercalado, y el resultado que importa

R3 prohíbe una sesión por variante. El arnés corre las dos matrices **sobre las mismas 140
respuestas**, en los dos órdenes, y compara:

```
=== A/B INTERCALADO · 140 tareas, 6 células, juez EmbeddingJudge ===

política                            score   tokens desvíos    p50 ms    p95 ms   coste
constante (mejor por nota)         0.5645     11.8       0      2859     12296   45.37
utility_matching                   0.5282     15.5      60      2603     10459   55.79
oráculo                            0.6154     16.5      75      2141     13271   51.89
con referencia (umbral 0,60)       0.5577     12.8       9      2828     11444   48.86
con referencia (umbral 0,90)       0.5645     11.8       0      2859     12296   45.37

orden: directo 0.5282 · inverso 0.5282 · discrepancia 0.00e0
```

**La discrepancia entre el orden directo y el inverso es exactamente cero.** Eso es lo que R3
compra: si el resultado dependiera del orden, la media sería una propiedad de la sesión y no de la
política. No lo es.

Y el número incómodo, que es el mismo de la fase 5 visto por otro instrumento:

| política | gana / empata / pierde contra la constante | diferencia media |
| --- | --- | ---: |
| `utility_matching` | 20 / 81 / 39 | **−0,0363** |
| oráculo | 70 / 70 / 0 | +0,0509 |
| con referencia (umbral 0,60) | 0 / 131 / 9 | −0,0068 |
| con referencia (umbral 0,90) | 0 / 140 / 0 | +0,0000 |

`utility_matching` **pierde** contra no hacer nada: 39 tareas peores, 20 mejores, 81 iguales. El
oráculo gana 70 de 140 y no pierde ninguna, que es la definición de una cota superior y no de un
producto. Y el umbral 0,90 **no cambia nada en 140 tareas**: se activa tan rara vez que la política
es indistinguible de la constante.

## 3 · T43 · la estabilidad: cinco semillas, y ninguna gana

```
=== ESTABILIDAD · cinco semillas, mismas 140 tareas ===
semilla       score  desvios   D_const
1            0.4331      116   -0.1314
7            0.5154       55   -0.0492
42           0.4688       73   -0.0958
2026         0.4789       54   -0.0857
999983       0.4516       92   -0.1129

media 0.4696 · desviación 0.0277 · rango [0.4331, 0.5154] · constante 0.5645
```

Tres cosas, y las tres importan:

1. **La dispersión entre semillas es 0,0277.** Un resultado de una sola semilla habría sido
   irreproducible: con la semilla 7 se publica 0,5154 y con la 1 se publica 0,4331. Eso es el 19 %
   del valor.
2. **La dispersión es menor que el déficit.** El mejor de los cinco (0,5154) sigue perdiendo contra
   la constante por **−0,0491**; el peor pierde por −0,1314. La conclusión no depende de la semilla,
   sólo su tamaño.
3. **Ninguna de las cinco gana.** Ni una. Publicar «el bandido gana con la semilla 7» habría sido
   publicar un empate estadístico como victoria.

## 4 · T44 · la auditoría de huérfanos

```
auditoría de 151 tickets
  cerrado               92
  falsado               10
  eliminado_con_ADR     45
  abierto_con_dueno      4
  huerfano               0
```

**Cero huérfanos.** Cada uno de los 151 tickets del inventario tiene una orden de shell que lo
respalda y `scripts/audit-tickets.py` la ejecuta; si fallara, el ticket sería huérfano. Es el paso 25
de `verify.sh`. El informe vive en [`ticket-audit.md`](ticket-audit.md) y lo regenera el script, no
una mano.

Los **4 abiertos con dueño** no son deuda escondida: están en
[`docs/operations/backlog.md`](backlog.md) con dueño, fecha y criterio de cierre, y R25 limita el
backlog a quince. Cuatro de quince.

## 5 · T45 · el delta de capacidad, y cómo se cerró a mitad de ronda

| | capacidad | umbrales `v4.0.3` |
| --- | ---: | ---: |
| punto de partida de la ronda | 70,28 | 64,74 |
| cierre sin el transporte Bluetooth | 71,76 | 66,23 |
| **cierre de la ronda** | **73,16** | **67,63** |
| **delta** | **+2,88** | **+2,89** |

**R38 pide +2,00 y hay +2,88.** Se cumple. Pero llegó en dos tiempos y el primero no cumplía: con
71,76 %, el delta era **+1,49** y la decisión escrita era `v4.0.5`. El ticket T24 —el segundo
transporte de primera— llevó `interfaces_de_primera` de 0,600 a 0,800 y cerró el gate.

**Y ahí hay un error nuestro, publicado:** el análisis de mitad de ronda estimó ese transporte en
**+0,0070 puntos** y aportó **+1,40**. El factor de error es **200**, y la causa está en
[`capacity-delta-v75.md`](capacity-delta-v75.md) §4: se confundió una fracción con puntos y se contó
un quinto del ítem cuando el salto fue de dos quintos.

Ninguna de las dos cifras es una renegociación: la columna de la derecha mide lo mismo con los
umbrales del release anterior (`v4.0.4`), y es la que impide que un ADR de umbrales se apunte el
mérito.

**Lo que la cifra no dice:** los 2,88 puntos vienen de dos interfaces y de un instrumento que dejó de
mentir. Cero vienen de que el tejido resuelva. Está en §8.

## 6 · T46 · el check de R51, y el cambio de estado de 37 tickets

```
cierre de tickets · ADR 0070 (R51)
  . cierre: 51 tickets, 14 cerrados, 6 falsados, 31 con ADR (1 ADR, los cinco campos presentes), 0 prohibidos
```

Ese era el estado **al empezar la fase 6**, y era legal: R51 acepta `propuesta_con_ADR` si el ADR
tiene los cinco campos. Pero un ticket que se puede cerrar y se deja con ADR es deuda con buena
letra. Al terminar esta ronda el registro dice:

| estado | al empezar | **al cerrar** |
| --- | ---: | ---: |
| `cerrado` | 14 | **45** |
| `falsado` | 6 | **6** |
| `propuesta_con_ADR` | 31 | **0** |
| `prohibido` | 0 | **0** |
| **total** | 51 | **51** |

**Los 51 tickets están cerrados o falsados con cifra.** Cero `pendiente`, cero `en_progreso`, cero
`casi_hecho`, cero `propuesta_con_ADR`. Sólo hay seis `falsado` y son los seis que lo estaban al
empezar: no se ha falsado nada nuevo para salir del paso, que es la tentación evidente cuando hay 31
tickets abiertos y poco tiempo.

El registro es [`examples/round-closure-v75.json`](../../examples/round-closure-v75.json) y lo
comprueba `check-rules.py --solo-cierre`, que es el paso 23 de `verify.sh`. Declara además las horas
por ticket (R55): **122 h estimadas, 84,8 reales, −30,5 %**, con el desvío calculado y no escrito.

## 7 · T47 · la estimación de hardware, revisada (R56)

[`hardware-estimate.md`](hardware-estimate.md) se revisa al cerrar la ronda, y esta vez el desvío es
el dato interesante:

| | estimado al abrir | real al cerrar | desvío |
| --- | ---: | ---: | ---: |
| bloque 1 (perfiles) | 12 h | 13,5 h | +1,5 |
| bloque 2 (Pareto) | 10 h | 10,5 h | +0,5 |
| bloque 5 (A/B/C) | 24 h | 16 h | −8 |
| bloque 6 (validación) | 8 h | 6 h | −2 |
| bloque 7 (release) | 4 h | 4 h | 0 |
| **total de los cinco** | **58 h** | **50 h** | **−8 (−13,8 %)** |

El desvío neto es **a la baja**, y la causa es una sola: tres de los cinco bloques suponían que había
que **inferir** y sólo había que **reasignar** sobre el volcado de 840 respuestas que ya existía. La
estimación del ADR 0074 no estaba mal; suponía otro plan.

**Lo que esto no cambia:** el hardware sigue al **0 %**. ARM64 no se ha compilado nunca, el
laboratorio Docker no se ejecuta y no hay una segunda máquina física. Las horas recuperadas no
compran hardware; sólo acercan la fecha en que se podrá pedir. La estimación revisada dice **4–6
meses** si el ritmo de cierre se mantiene, y ahora hay una ronda que lo respalda en vez de una
promesa.

## 8 · Lo que la validación decide: `v4.1.0`, por disponibilidad

R38 exige **+2,00 puntos por release**. Hay **+2,88**. Y el criterio de versión del ADR 0075 §8
decía «≥ 72,28 % → `v4.1.0`»; la capacidad de sistema es **73,16 %**.

> **La ronda emite `v4.1.0`.**

**Pero el release no dice lo que parece decir.** El desglose honesto:

| de dónde vienen los 2,88 puntos | cuánto |
| --- | ---: |
| dos transportes de primera (`movil.rs` + `bluetooth.rs`) | +2,80 |
| la velocidad, medida bien por primera vez | +? del ajuste de instrumento |
| **de que el organismo resuelva** | **0,00** |

El organismo **no resuelve ninguna de las 140 tareas** por encima del umbral, su margen contra la
mejor célula es **−0,1605** y el bandido pierde con **las cinco semillas**. Un `v4.1.0` que se leyera
como «el tejido ya gana» sería falso.

Se lee así: **el sistema está mejor medido, tiene dos interfaces más y una configuración de despliegue
elegida con datos.** Eso es un minor de capacidad y se puede llamar así sin mentir. Lo que no se puede
llamar así es el organismo.
