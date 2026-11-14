# Ronda 96 · cierre · «el tejido gana o se dice que no puede»

> **Prompt 96.** Base `v4.3.13` · capacidad al abrir **69,27** · objetivo R38 **70,92**.
> **86 tickets en 9 fases** (el prompt declara 88 y 10; gana el árbol — `desacuerdo-p96.md` §4).
> **0 generaciones ejecutadas de las 460 declaradas**, y se devuelven (R166).

## 1 · El bloque de cierre

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│ RONDA 96 · CIERRE                                                                │
├──────────────────────────────────────────────────────────────────────────────────┤
│ versión emitida            : v4.3.14 (parche)                                    │
│ capacidad al abrir         : 69,27                                              │
│ capacidad al cerrar        : 69,27                                              │
│ Δ frente al release anterior (v4.3.13) : +0,00                                  │
│ Δ frente a la base de R38 (68,92)      : +0,35                                  │
│ Δ de SISTEMA vs v4.1.0 (el que cuenta) : −2,38                                  │
│ objetivo 70,92             : FALTA 1,65                                         │
│ ¿se emite minor?           : NO (R38)                                           │
├──────────────────────────────────────────────────────────────────────────────────┤
│ H1 margen en estado, no puntos : CERRADO (real 0,0492 vs publicado 3,9836)      │
│ H2 el tejido empata            : CERRADO (11 / 22 · causa: composicion)         │
│ H3 el software no llega        : CERRADO (0,335 disponible vs 1,65 que falta)   │
├──────────────────────────────────────────────────────────────────────────────────┤
│ P1 margen real 0,0492          : ✔ 0,04918                                       │
│ P2 el tejido gana ≥ 17/22      : ✗ falsada (11 de 22)                            │
│ P3 tokens ≤ +15 %              : ✗ falsada (+214,5 %)                            │
│ P4 la ablación nombra la causa : ✗ falsada (`composicion`, signo negativo)        │
│ P5 una fuente conserva ≥ 1,0   : ✔ 1,9672 y 1,8590                               │
│ P6 cierra < 70,92              : ✔ 69,27                                         │
│ P7 el censo tiene cifra        : ✔ 896 de 911 docs · 6 lotes (no 40)             │
├──────────────────────────────────────────────────────────────────────────────────┤
│ tejido vs router           : 11 / 22 discordantes · p 1,0 · causa `composicion`  │
│ mecanismo cableado         : NO (neto del banco: −11 y −7)                       │
│ calibración medida         : NO · cota 0,8 puntos                                │
│ traducción                 : 896 docs antes / 895 después · checks 48 → 50       │
│ las dos condiciones        : release 72,6033 (cruza sí) · compra 80,00 (cruza no)│
│ pasos de la puerta         : 149/149 · 149 / 144 / 142 / 137                     │
│ tests Rust / Python        : 1420 / 949                                          │
│ generaciones               : declaradas 460 · ejecutadas 0  (R166)               │
│ ADR nuevos                 : 0217 · 0218 · 0219 · 0220 · 0221 · 0222             │
├──────────────────────────────────────────────────────────────────────────────────┤
│ DISPARO CUMPLIDO: sí, por la segunda vía — se publica la tabla de que no puede   │
│ ¿acercó al objetivo? no · desviación: 0,00 puntos                                │
│ DECISIÓN QUE LA RONDA DEJA AL TITULAR: la compra cruza R38 (72,6033) y no la    │
│   condición A (80,00). Decisión suya (ADR 0061 B). Esta ronda no la toma.        │
│ PRIMERA FRASE DEL PROMPT 97: «El tejido no gana; el cuello es la agregación y    │
│   está nombrado: cinco estrategias, 0 de 5. La pregunta de la 97 es si existe    │
│   una sexta, y cuánto cuesta averiguarlo.»                                       │
└──────────────────────────────────────────────────────────────────────────────────┘
```

## 2 · Lo que la ronda cambia, y no es la cifra

**La cifra no se mueve: 69,27 → 69,27.** Esa es la noticia y está en la primera línea del bloque.
Lo que la ronda cambia son cuatro cosas, y las cuatro tienen su ADR:

| # | qué | cifra | ADR |
| ---: | --- | --- | --- |
| 1 | **el cuello era la agregación**, no el banco ni la potencia | **0 de 5** estrategias baten al router | [0221](../adr/0221-el-cuello-era-la-agregacion.md) |
| 2 | **el margen tiene unidad**: son puntos, no estado | **0,0492**, no 3,9836 | [0217](../adr/0217-el-margen-con-unidad.md) |
| 3 | **las dos condiciones, en una tabla** | **72,6033** cruza el release y no la compra | [0220](../adr/0220-dos-condiciones.md) |
| 4 | **la traducción tiene precio** | **469,0 h** medidas, 1 documento hecho | [0219](../adr/0219-publishing-in-english.md) |

## 3 · Las tres hipótesis, una por una

### H1 · El margen estaba en estado, no en puntos — **cerrada**

`tareas_compuestas_resueltas` publicaba **3,9836** y su techo real son **0,0656 puntos**. El margen
es **0,0492**, y la rampa ejecutada da las cuatro filas: 0,0164 → 0,0328 → 0,0492 → 0,0656.

**El precio del error:** cinco rondas nombrando ese ítem como «la palanca del minor». No era una
palanca de 3,98; era una de 0,05, y el ítem **no puede pagar un minor ni siendo perfecto**.

### H2 · El tejido empata — **cerrada, y con la causa nombrada**

No es un empate sin diagnóstico. Es un empate **porque la agregación elige en vez de componer**, y
eso se mide: **140 de 140** respuestas del tejido son literalmente **la de una sola célula**; **0
síntesis**. Cuando se fuerza a componer de verdad (`union_corroborada`, `fusion_conclusion`), el
tejido **pierde** (−11 y −7) y cuesta hasta **+214,5 %** de tokens.

### H3 · El software no llega y el hardware sí — **cerrada, y elevada**

| ruta | disponible | cruza |
| --- | ---: | --- |
| software medido con instrumento válido | **0,335** | **no** (faltan 1,65) |
| hardware (dos nodos, 360 USD) | **3,3333** → **72,6033** | **cruza R38, no la condición A** |

**La condición que bloqueaba la compra no era la del release.** Se publican juntas y la decisión se
eleva al titular (R171.3).

## 4 · Las tres predicciones falsadas, con su tabla (R108)

| estrategia | compone | tejido | router | ventaja | `p` | tokens |
| --- | :---: | ---: | ---: | ---: | ---: | ---: |
| `seleccion` (ablación) | no | 11 | 11 | **+0** | 1,0 | 2 366 |
| `consenso_numerico` | sí | 10 | 10 | **+0** | 1,0 | 2 459 (+3,9 %) |
| `consenso_textual` | sí | 11 | 11 | **+0** | 1,0 | 2 381 (+0,6 %) |
| `union_corroborada` | sí | 8 | 19 | **−11** | 0,0522 | 1 879 (−20,6 %) |
| `fusion_conclusion` | sí | 7 | 14 | **−7** | 0,1892 | 7 442 (**+214,5 %**) |

**Ninguna se cablea.** No hay neto positivo que cablear (R164), y la que más gana en una categoría
pierde el banco.

## 5 · El presupuesto, declarado y devuelto (R166)

| fase | declarado | ejecutado | devuelto |
| --- | ---: | ---: | ---: |
| 2 · el tejido contra el router | 280 | **0** | 280 |
| 3 · las dos fuentes | 140 | **0** | 140 |
| margen | 40 | **0** | 40 |
| **total** | **460** | **0** | **460** |

**Cero, y no por accidente.** Los datos ya estaban en disco: `emergence-raw-v2.json` traía las 840
filas y `calidad-banco-v94.json` las 140 tareas. Gastar 420 generaciones en re-medir lo ya medido
habría sido comprar dos veces la misma respuesta.

## 6 · Lo que la ronda 97 hereda, con su cifra

1. **Una sexta estrategia de agregación** que gane **17 de 22** discordantes con `p < 0,05` y
   ≤ +15 % de tokens. Precio: **280 generaciones**. Es la única ruta de software que queda.
2. **Los cinco lotes de traducción**: **854 documentos**, **419,1 h** medidas.
3. **La hoja ciega de `creatividad`**: 20 filas esperando una persona (R125). 15 minutos.
4. **La decisión del hardware**, en manos del titular: 360 USD, 108 USD/punto.

**Ninguna de las cuatro se puede cerrar con «no aplica».** Cada una lleva dueño, fecha y criterio en
`docs/operations/backlog.md` (**9 de 15**).
