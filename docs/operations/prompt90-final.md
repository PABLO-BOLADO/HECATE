# Prompt 90 · cierre final

> **Ronda 90 · 78 tickets · 8 fases · 7 reglas nuevas (R135–R141).** Este documento es el bloque de
> cierre que el §7 del prompt pide, con la cifra delante y sin adornos.

## 1 · La cifra

| | |
| --- | ---: |
| base (`v4.3.7`, commit `be4845b`) | **68,92** |
| **medida al cerrar** | **69,85** |
| **Δ de la ronda** | **+0,93** |
| objetivo de R38 | 70,92 |
| **¿cumple R38?** | **NO** (faltan 1,07) |
| release | **`v4.3.8`** (patch), no `v4.4.0` |

**R38 no se mueve.** Sigue en **+2,00** desde 68,92
([ADR 0181](../adr/0181-techo-estructural.md), [ADR 0182](../adr/0182-release-decision.md)).

## 2 · El reparto de tickets, contado por el libro de obra

| fase | título | tickets | estado |
| ---: | --- | ---: | --- |
| 0 | Baseline, la regla y el tablero ordenado | 10 | `cerrado` |
| 1 | El tablero y la auditoría de la fuente | 8 | `cerrado` |
| 2 | `calidad_del_banco` con el juez vigente | 10 | `cerrado` |
| 3 | Latencia y tokens, con rango | 10 | `cerrado` |
| 4 | El pool de 2 y la consulta adaptativa | 12 | `cerrado` |
| 5 | Re-derivar los ítems que dependen del pool | 8 | `cerrado` |
| 6 | La capacidad y los cuatro ejes, re-medidos | 10 | `cerrado` |
| 7 | El hardware, con cifra, y el release | 10 | `cerrado` |
| | **total** | **78** | **78 de 78** |

`10 + 8 + 10 + 10 + 12 + 8 + 10 + 10 = 78`, que es `tickets_declarados` en
`rounds/v90/ledger.json` (R132).

## 3 · Lo que la ronda encontró, con su cifra

### Las tres predicciones que se falsaron

| # | predicción | medido | veredicto |
| --- | --- | ---: | --- |
| **P1** | `calidad_del_banco` ≥ 0,62 | **0,5265** | **falsada** |
| **P2** | p50 ≤ 2 400 ms | **9 717,2 ms** | **falsada** |
| **P3** | `tokens_por_tarea` ≥ 0,90 | **0,4921** | **falsada** |

**Coste de adoptar los tres: −3,02 puntos, y NO se adoptan.** No fue un fallo de la ronda: fue el
instrumento dejando de mentir. Los tres ítems estaban **por encima** de su valor real, y ese valor
real se publica en el artefacto de cada predicción. Lo que no se hace es **cobrarlo**: la fórmula
sigue leyendo `examples/policies-ab-v39.json`, que no se ha tocado, así que los ítems con fuente
retirada —**7 de 25, peso 0,25**— siguen alimentando la cifra. Adoptarlos es `V90-1`, con su precio
escrito.

### Las dos que se cumplieron

| # | predicción | medido | veredicto |
| --- | --- | ---: | --- |
| **P4** | adaptativa bate a `k = 3` fijo | +7 resueltas, −38,8 % tokens | **se cumple**, y **no distingue**: `k = 2` fijo también la cumple |
| **P5** | `cobertura_coste` ≥ 0,55 | **0,6714** | **se cumple**, y su Δ es 11× el criterio |

### La que decide

| # | predicción | medido | veredicto |
| --- | --- | ---: | --- |
| **P6** | capacidad ≥ +1,50 | **+0,93** | **falsada** (faltan 0,57) |

## 4 · Los doce defectos que encontró la ejecución

Los diez primeros los encontró un comando. **Los dos últimos, no**: los encontró una suma que no
llegaba, y por eso son los que más dicen de cómo se trabaja aquí.

| # | defecto | cómo apareció |
| ---: | --- | --- |
| 1 | `procedencia` obligatoria en `Item` rompió 4 controles negativos | la puerta, no el diff |
| 2 | R136 acusaba a los vecinos (regex codiciosa) | la puerta |
| 3 | R137 contaba 21 de 25 ítems | la puerta |
| 4 | R138 acusaba un artefacto que usa otro nombre de campo | la puerta |
| 5 | **R135 codificaba la afirmación del prompt** en vez de la causa | la puerta en rojo (paso 114) |
| 6 | la regla nunca se había ejercitado contra un caso malo | la autoprueba |
| 7 | **`check-rules.py` anclado a la ronda 89** | R128 falló correctamente al exigir 8 fases |
| 8 | R124 sumaba ejes no aditivos (1 770 donde el documento dice 430) | la puerta |
| 9 | el split del corpus sin regenerar | 2 tests rojos |
| 10 | **`_decidir_si_es_medible` escondía una bajada de 6 858 ms** | R139 sin ejecutar su comprobación 4 |
| 11 | **siete documentos daban el −3,02 por cobrado**, y no se cobró | sumar a mano y no llegar |
| 12 | **la puerta anunciaba 107 pasos y ejecutaba 108** | el hook pre-push, en la fase 6 |

El nº 10 es el más caro: `medible = diferencia >= delta` declaraba `no medible` una caída de **6 858
ms**. R139.4 prohíbe afirmar una **mejora** por debajo del ruido; aplicado a un empeoramiento grande,
**esconde la bajada**, que es lo que R11 prohíbe. Se corrigió a `abs()` y se añadió `direccion`.

El nº 11 es el más incómodo. `contraste-p5`, `fase-4-closures`, `fase-5-closures`, `contraste-p6` y
`capacidad-fuentes` contaban el **−3,02** de las fases 1–3 como pagado, y `policies-ab-v39.json` no se
tocó en toda la ronda: la fórmula nunca lo leyó. Los siete lo contaban **en la dirección halagadora**
—una ronda que paga su precio en puntos suena mejor que una que mide y aplaza—. Ningún control lo
cazó porque ningún control compara la prosa con el código; lo cazó escribir `r38-v90.md` y no llegar
a la cifra. Los siete están corregidos y el defecto queda abierto como familia de control.

El nº 12 es el más barato de arreglar y el más caro de no ver: el cuarto número de la puerta estaba
escrito a mano (`107`) al lado de otros tres que sí se habían actualizado (`120/115/113`). La cuenta
era **108**, y los otros tres la confirmaban ($115-7$ y $113-5$). Anunciaba **un paso menos** de los
que corría, así que ningún `[N/N]` intermedio lo delataba. Ahora se **deriva**.

## 5 · Las siete reglas nuevas

| regla | qué impide |
| --- | --- |
| **R135** | un tablero que no se ordena por margen × antigüedad |
| **R136** | que un ítem se alimente de un instrumento retirado sin ADR |
| **R137** | que la antigüedad de una fuente se escriba a mano |
| **R138** | que se re-mida con otro instrumento sin declarar los dos |
| **R139** | publicar latencia con una corrida, sin rango ni Δ mínima |
| **R140** | que el tamaño de la consulta lo decida una constante |
| **R141** | decidir hardware sin cifra y sin recomendación explícita |

La puerta pasa de **113 a 120 pasos**, y los cuatro números viajan juntos (**120 / 115 / 113 / 108**). El cuarto se **deriva** (120 − 5 − 7): escrito a mano decía 107 y el hook ejecutó 108, tumbando el push de la fase 6.

## 6 · Los cuatro hallazgos que quedan abiertos

| ticket | qué | margen | coste |
| --- | --- | ---: | --- |
| `V90-1` | `calidad_del_banco` mide con instrumento retirado | **−0,154** | $0 |
| `V90-2` | `capacidad_solo_tejido` sin re-derivar tras R113 | **+0,750** | $0 + ablación |
| `V90-3` | `cobertura_coste` premia consultar menos | a determinar | reabrir ADR 0118 |
| `V90-4` | `tareas_compuestas_resueltas` exige re-correr el banco | **+3,88** | **generaciones** |

Y el bloqueo con precio: **`nodos_fisicos` +3,33 por ~$360**
([`hardware-recomendacion-v90.md`](hardware-recomendacion-v90.md)).

## 7 · El backlog

**8 de 15** abiertos, todos con dueño, fecha y criterio de cierre: los **4 de hardware** (bloqueados
por decisión, ADR 0061) y los **4 de esta ronda**. **0 huérfanos**, según `audit-tickets.py` sobre **155**
tickets: 92 `cerrado`, 10 `falsado`, 45 `eliminado_con_ADR` y 8 `abierto_con_dueno`.

## 8 · Lo que se declara sin medir, y por qué es legal

| hueco | estado | por qué no se rellena |
| --- | --- | --- |
| 21 etiquetas humanas | `0 de 21` | las pone una persona (R125) |
| calibración del juez (20 % de R84) | sin referencia humana | ídem |
| segunda célula de 3B | no medida | ADR 0171 |
| matriz A/B/C/D degenerada | 1 `Specialist` | R76 |
| arm64 real | nunca compilado | no hay placa (ADR 0061) |
| vía C | no medida | no hay dos máquinas |

`medido: false` es un estado legal. Repetirlo con la misma excusa no lo es (R124), y por eso cada fila
tiene arriba su **condición de cierre**.

## 9 · La puerta, al cerrar

```
[120/120] · árbol limpio · HEAD == origin/main · tag v4.3.8
```

## 10 · La frase que resume la ronda

> **La ronda 90 sube 0,93 por un solo concepto y mide 3,02 que no cobra.** Los tres ítems re-medidos
> están mejor medidos y siguen en la fórmula con su valor viejo: eso es una deuda declarada, no una
> bajada pagada. Lo que se ganó no son puntos: es que la cifra signifique algo.
>
> **El sistema no ha cambiado de escala, y el documento lo dice.** Los cuatro márgenes grandes siguen
> donde estaban, cada uno con su condición y su precio. El único con factura conocida son dos placas de
> **$360** que valdrían **+3,33 puntos**, y la recomendación es **esperar**: la condición A del
> ADR 0061 está en 2 de 4 —capacidad 62,94 % frente a 80 %— y comprar ahora sería comprar contra la
> cerradura del ADR que gobierna la compra.
