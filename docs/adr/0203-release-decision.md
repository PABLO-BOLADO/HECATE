# ADR 0203 · Decisión de release de la ronda 93: `v4.3.11`, no `v4.4.0`

- **Fecha:** 2026-11-19
- **Ronda:** 93
- **Estado:** aceptado
- **Sustituye en su función a:** [ADR 0197](0197-release-decision.md) (ronda 92)

## Contexto

La ronda 93 abrió con un defecto de contrato: **el contrato de generación tiene tres parámetros y el
segundo trunca**. La instrucción del banco, el tope de tokens y la plantilla de completion no estaban
declarados en un solo sitio, así que el banco medía una combinación que el producto no ejecutaba. La
primera fase midió el defecto: con el tope por defecto (**64**) el **85,71 %** de las respuestas salía
truncado; con el tope del contrato nuevo (**512**) el **0,00 %**.

La ronda escribió el contrato (`examples/contrato-definitivo-v93.json`), lo hizo gobernar sobre la
constante del arnés (`arnes.MAX_TOKENS = tope`), midió **234 generaciones** sobre **39 piezas × 6
celdas** y ejecutó la rampa del ítem nombrado para el minor.

## La cifra

| | |
| --- | ---: |
| capacidad al abrir la ronda (release `v4.3.10`) | **68,23** |
| capacidad al cerrarla | **69,07** |
| **Δ frente al release anterior** (R90, R103) | **+0,84** |
| base de R38 | **68,92** |
| **Δ frente a la base de R38** | **+0,15** |
| objetivo de la `v4.4.0` | **70,92** |
| **falta para el objetivo** | **1,85** |

## Decisión

**Se emite `v4.3.11`.** R38 exige **+2,00 sobre 68,92** —es decir **70,92**— y la ronda entrega
**69,07**, un **+0,15**. No se cumple, y por tanto **no hay minor**.

**El `+0,84` frente al release anterior es real y se publica.** Lleva la cifra **por encima de la base
de R38 por primera vez desde la ronda 87**, y eso también se publica: el sistema **no ha perdido**
terreno, ha ganado 0,15 puntos netos sobre el suelo que R38 fijó. Pero **0,15 no son 2,00** y R38 no
tiene escala móvil.

## Por qué la palanca valió 0,84 y no lo que el ítem nombrado prometía

El ítem nombrado para llegar a 70,92 era **`tareas_compuestas_resueltas`**, con margen **+3,89** y
condición escrita `0,029 → 0,53`. La fase 6 ejecutó la rampa y midió el máximo alcanzable:

| confirmaciones | valor | delta | base necesaria para 0,53 |
| ---: | ---: | ---: | ---: |
| 1 de 4 | 0,028689 | 0,0000 | **129,3 ⟵ imposible** |
| 2 de 4 | 0,057377 | +0,1148 | **64,7 ⟵ imposible** |
| 3 de 4 | 0,086066 | +0,2295 | 43,1 |
| 4 de 4 | **0,114754** | **+0,3443** | **32,3** |

**La condición `0,029 → 0,53` exige resolver 32,3 de 61 tareas compuestas y hoy se resuelven 7.** El
máximo que la rampa alcanza es **+0,3443**, no **+3,89**: el margen del ítem es el techo, no la palanca.
La diferencia entre 3,89 y 0,34 es la misma que la ronda 88 aprendió con el eje de capacidad —**un
margen no es una promesa, es cuánto falta**—.

## El resultado negativo de la fase 5, publicado

La ronda construyó un banco compuesto (39 piezas × 6 celdas, sellado antes de medir, R72) y el
resultado **fue negativo**: menos truncamiento (21,7 % → 11,1 %), **más** composición (20 → 23), y
**menos** acierto. Se publica tal cual, con el mecanismo investigado:

| comparador | tope 96 | tope 512 |
| --- | ---: | ---: |
| A (`acierta()`, igualdad estricta) | **8** | **6** |
| B (contención) | **0** | **0** |

**El comparador por contención da 0 en los dos volcados.** Es decir: el estadístico que la ronda publica
mide «el último dígito coincide», no «la tarea compuesta se resolvió». La caída de 8 a 6 es real y
**mide menos de lo que su nombre dice, en los dos volcados por igual** (R14: el instrumento cambió, se
declara y no se re-mide la falsación).

## Las siete predicciones, contrastadas

| # | predicción | veredicto |
| ---: | --- | --- |
| P1 | el `throughput` sube ≥ 0,40 al separar unidades | **✔** 0,013835 → **0,432297** (+0,8369) |
| P2 | el contrato elimina el truncamiento y sube la nota | **✗ falsada**: trunca 0,00 % pero la nota no sube con significación |
| P3 | el tope por defecto 64 es menor que 96 | **✔** 64 < 96 medido |
| P4 | el banco compuesto sube el acierto | **✗ falsada**: 8 → 6 |
| P5 | la composición sube con el tope | **✗ falsada**: sube la composición (20 → 23), baja el acierto |
| P6 | la ronda alcanza 70,92 | **✗ falsada**: 69,07 |
| P7 | el traspaso queda en 0 de 0 abiertos | **pendiente** hasta el cierre |

**Cuatro de siete falsadas.** Se publican las cuatro. Una ronda que falsa más de lo que confirma y lo
escribe es una ronda que mide; el defecto sería tener siete verdes y ninguna cifra nueva.

## Consecuencias

1. **La `v4.4.0` sigue sin emitirse.** Hace falta **+1,85** más, y R38 exige un minor de **+2,00**
   completo sobre la base, no sobre el release anterior.
2. **El contrato queda cableado y gobernando** ([ADR 0199](0199-contract-three-params.md)): los tres
   parámetros viven en un artefacto sellado y el arnés los obedece.
3. **El ítem nombrado para el próximo minor sigue siendo `tareas_compuestas_resueltas`**, pero su
   condición escrita ya no es creíble: `0,029 → 0,53` exige 32,3 de 61 tareas. La ronda 94 abre con
   la obligación de **reescribir la condición con la rampa medida** o de nombrar otro ítem (R124).
4. **El hardware no se compra** ([`techo-v93.md`](../operations/techo-v93.md) §7): la condición 1 del
   [ADR 0061](0061-hardware-decision.md) exige 80 % y comprar dos nodos llega a 72,40.

## Lo que este ADR no dice

No dice que la ronda haya fallado. Dice que **la cifra no llegó a 70,92** y que por eso el release es
un parche. Las tres cosas que la ronda sí entregó —contrato cableado, truncamiento a cero, `throughput`
con unidad— están en el árbol y en la puerta, con sus 137 pasos en verde.
