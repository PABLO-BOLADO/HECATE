# ADR 0117 · Release `v4.4.0`: el bus está dentro, y la cifra dice cuánto

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R38, R51, R83–R87 · relacionado con [ADR 0112](0112-cell-bus-in-ingress.md),
  [ADR 0113](0113-multi-component-judge.md), [ADR 0114](0114-pool-two-specialists.md),
  [ADR 0115](0115-capacity-with-full-architecture.md), [ADR 0116](0116-verdict-is-how-much.md)

## 1 · La decisión

**`v4.4.0`.** No `v4.3.1`. Los tres criterios del prompt se cumplen:

| criterio para `v4.4.0` | estado |
| --- | --- |
| el bus está cableado | **sí** — `ingress.rs` lo importa, 3/5 capas por petición, test HTTP real y A/B con `HECATE_BUS=0` |
| los cuatro ejes están medidos con cifra | **sí** — `examples/manifestacion-v81.json` |
| el juez multi-componente está implementado | **sí** — 3/3 componentes, pesos 40/40/20, desglose por tarea |

**`v4.3.1` habría sido un parche.** Lo entregado no es un arreglo: es la primera medición de la
premisa con el sistema que la premisa describe.

## 2 · Los cuatro ejes

| eje | cifra | nivel | cuello |
| --- | --- | --- | --- |
| **capacidad** | **4** solo-tejido / **12** solo-router · `p = 0,0768` | `manifiesta parcial` | agregación |
| **cobertura/coste** | **10,483** vs **10,898** tareas/1 000 tok | `manifiesta parcial` | coste del consenso |
| **coherencia** | **0,5000** vs 0,1667 (consultadas/disponible) | `manifiesta parcial` | reparto |
| **versatilidad** | **0** categorías de 2 | `no manifiesta` | pool |

**Tres en `manifiesta parcial`, uno en `no manifiesta`, ninguno cerrado.** El detalle y los tres
denominadores de la coherencia están en
[`manifestacion-v81.md`](../benchmarks/manifestacion-v81.md).

## 3 · Lo que de verdad ha cambiado

No es que el tejido gane. Es que **ha dejado de perder de forma demostrable**:

| | `v4.3.0` | `v4.4.0` |
| --- | ---: | ---: |
| solo-tejido / solo-router | **0 / 22** | **4 / 12** |
| `p` | **4,77e-07** | **0,0768** |
| lectura | pierde, y con significación | **la diferencia no es significativa** |
| cobertura contra el router | **7,87× a favor del router** | **1,04×** |
| `Specialist` | 1 | **2** con nichos distintos |

**Las tres piezas de R86 cambiaron a la vez** y R14 cubre volver a medir con otro sistema. Lo que no
cambia es la premisa: la superioridad es un teorema (ADR 0111).

## 4 · Los cuatro errores que se encontraron y se corrigen antes de publicar

Se enumeran porque son el trabajo real de la ronda, no un apéndice:

1. **El eje de capacidad medía un oráculo.** La primera versión elegía la respuesta del tejido con la
   nota del juez sobre la tarea que estaba midiendo. Dio `6 / 0`, nivel `manifiesta`, y **era falso**:
   `solo_router = 0` es imposible en un banco real y es la firma del fallo. Corregido a
   *Self-Consistency* puro.
2. **La prueba binomial miraba la cola equivocada.** Con 4 sobre 16 daba `p = 1,0`; el valor correcto
   es `0,0768`. Se validó contra la cifra ya publicada de la ronda 80 (`k = 0`, `n = 22` →
   `4,77e-07`), que reproduce exactamente.
3. **`state_sync` contaba solo los estados aceptados.** En un nodo sin pares no entra ninguno, así
   que la capa aparecía en cero y no se podía distinguir «no corre» de «no hay células». Lo encontró
   el test de integración en su primera ejecución.
4. **El script del pool ocultaba un nicho.** Filtraba a `{candidato, mejor_previo}` y reducía a uno lo
   que el juez nuevo ve como dos `Specialist`.

**Ninguno de los cuatro llegó a publicarse como cifra buena.** Los tres primeros se detectaron por
una comprobación cruzada —la firma imposible, la reproducción de una cifra conocida, el test de
extremo a extremo—; el cuarto, al leer el detalle por categoría.

## 5 · Capacidad global: no se mueve, y no tiene que moverse

La fórmula da **74,41 %**, igual que en `v4.3.0`. **Un instrumento mejor no es una capacidad más.**

R38 se cumple contra `v4.1.0`: **+2,76 ≥ +2,00**, con los mismos umbrales. La comparación de R38 es
contra la línea base del release, no contra la ronda anterior, y por eso el release no depende de que
la fórmula suba.

**Si la cifra hubiera subido al cambiar de juez, sería una bajada de exigencia disfrazada.** No subió.

## 6 · El pool: el juez revela lo que el pool ya tenía

El candidato descargado (`qwen2.5-coder-1.5b`, 1 117 MB) **no cumple R71**: Δ −0,0852, `p = 0,777`,
tokens ×3,05. **No entra, y se dice.**

Y aun así **R85 se cumple**, porque el juez de tres componentes revela que el pool ya tenía **dos**
`Specialist` de nicho distinto —`llama-3.2-3b` en matemáticas y código, `qwen2.5-3b` en
conocimiento— y el juez de una componente los aplanaba en uno.

> **Un cuello puede estar en el instrumento y parecer que está en el objeto.** La ronda 80 concluyó
> «falta un modelo»; en parte, lo que faltaba era **ver** el que ya había.

## 7 · Puerta

**74 pasos**, todos en verde: 68 con `SKIP_RUST=1`, 66 con `SKIP_PYTHON=1`, 55 con las dos. Cinco
pasos nuevos, uno por regla, más el control negativo que demuestra que **las cinco saben fallar**
(`scripts/test-negative-control-r81.py`, 5/5).

## 8 · Lo que este release **no** afirma

- **No afirma que el tejido sea más inteligente hoy.** Afirma que la arquitectura que la premisa
  describe está construida y medida, y que la diferencia medida **no es significativa**.
- **No afirma que la agregación sea la correcta.** Es el cuello que la cifra nombra y el trabajo de la
  ronda 82.
- **No toca el hardware.** Sigue al **0 %**.
- **No declara `artefacto`.** R82 y R87 lo prohíben, y además hay cuatro cifras accionables.

## 9 · El plan, un cuello por eje

Los cuatro cuellos son **el mismo problema visto desde cuatro sitios**: la coordinación **consulta
bien y compone mal**.

| cuello | qué lo ataca en la ronda 82 |
| --- | --- |
| agregación | composición multi-paso: partir la tarea y asignar cada paso a la célula cuyo nicho lo cubre |
| coste del consenso | que el consenso resuelva más, no que consulte menos |
| reparto | desempate por verificación en vez de por parecido |
| pool | asignar por nicho en vez de votar por igual |
