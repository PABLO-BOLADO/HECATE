# Estimación de trabajo hasta hardware propio — revisada al cerrar la ronda 78

> **R56.** Este documento se publica **al inicio** de cada ronda y se **revisa al final**. Si la
> revisión dice «queda más que la ronda anterior», el release no se emite hasta explicar por qué.
>
> **Ronda de esta revisión: 78.** Fecha: 2026-11-06.
> Los dos relojes se publican **separados** en §0, con su aritmética al lado.

## 0 · Los dos relojes, separados (ronda 78)

Mezclar los dos es lo que permitió **seis rondas** de «el hardware está bloqueado» sin fecha. Se
publican por separado porque **no se desbloquean con lo mismo**:

| reloj | semanas | fecha | se desbloquea con | ¿se movió esta ronda? |
| --- | ---: | --- | --- | --- |
| **software** | **5–8** | 2027-01-10 | trabajo | **sí, −4 semanas** |
| **hardware** | **6–8** | 2027-04-15 | **compra** (ADR 0061 B) | **no, y se dice por qué** |

**Por qué el de software baja 4 semanas:** la ronda 78 cierra **70 de 70** tickets y, sobre todo,
**cierra por falsación tres de los cinco bloques** que quedaban abiertos. Un bloque falsado con
medición **no vuelve**: la ronda 77 dejó «P2», «banco homogéneo» y «más especialistas» como trabajo
futuro, y la 78 los ha ejecutado y falsado los tres. Lo que queda es más pequeño y está mejor
acotado:

| bloque | estado tras la ronda 78 |
| --- | --- |
| P2 · componer por paso | **falsado**: peor sobre las mismas tareas, cero en validación |
| banco de formato homogéneo | **falsado**: 0,4238 frente a 0,4284 |
| más especialistas | **evaluado**: 20 candidatas, todas empeoran; hace falta hardware |
| el instrumento de latencia | **resuelto**: 30,4 ms, declarado en ADR 0097 |
| un efecto que se reproduzca | **abierto**, y es el único grande que queda |

**Por qué el de hardware NO baja una sola semana:** no se ha comprado nada. Y esta ronda lo deja más
claro que las anteriores: **el desbloqueo del especialista número dos no es código, es un modelo que
no está en la máquina.** La ronda lo dice con la cifra delante —veinte sustituciones, todas
negativas— y eso convierte el «haría falta hardware» en una afirmación medida en vez de una excusa.

Decir que el reloj de hardware baja sería **contar trabajo de software como avance de hardware**, que
es lo que la R10 prohíbe.

> **Condición que se declara aquí y que ya se ha cumplido una vez:** el reloj de hardware lleva
> **tres revisiones consecutivas** en 6–8 semanas sin moverse (rondas 73, 74 y 75). A partir de
> ahora se publica como **bloqueo permanente** y deja de contarse como espera. Un bloqueo que se
> renueva sin cambiar de estado no es una estimación.

## 1 · Las dos estimaciones, y la única diferencia entre ellas

No son dos proyectos distintos. Es el mismo trabajo, hecho de dos maneras.

| escenario | condición | semanas | meses |
| --- | --- | ---: | ---: |
| **R51 se respeta** | cada ronda cierra el 100 % de sus tickets (cerrado, falsado o ADR) | 16–23 | **4–6** |
| **patrón anterior** | cada ronda deja 20–30 abiertos | 40–56 | **10–14** |

La diferencia no es técnica: es **si los tickets se cierran**.

## 2 · Trabajo restante por fase (escenario R51 respetado)

| fase | trabajo restante | semanas | fecha estimada |
| --- | --- | ---: | --- |
| **Ronda 75 · instrumento, tesis, Pareto, especialización, validación y release** | **cerrada: 51 de 51**, 0 `propuesta_con_ADR`, release `v4.1.0` | **4–5** | 2026-11-06 ✅ |
| **Ronda 76 · la inteligencia colectiva medida** | **cerrada: 45 de 45**, release `v4.1.1`, banda 0,60 confirmada (6/40, `p = 0,0156`) | **2–3** | 2026-11-06 ✅ |
| **Ronda 77 · el tejido heterogéneo, medido y publicado** | **cerrada: 48 de 48** (40 cerrados, 8 falsados), release `v4.1.2`. **No mueve la capacidad**: el banco compuesto no está en la fórmula y el `ttft` sube a 222,8 ms | **3–4** | 2026-11-06 ✅ |
| Ronda 78 · composición y formato | banco de formato homogéneo, P2, más especialistas, fiabilidad real | 3–4 | 2027-02-10 |
| Ronda 79 · estabilización | lo que dejen las dos anteriores | 1–2 | 2027-02-24 |
| Ronda 80 · validación en placa | exige el reloj de hardware | 1–2 | 2027-03-10 |
| **Subtotal software** | | **9–14** | |
| Hardware · formatear Jetson, validar ARM64 en placa | ADR 0054 dejó el binario; falta ejecutarlo | 2–3 | |
| Hardware · nodo 2 (segunda máquina física) | sin ella no hay `RTO` real ni failover de verdad | 2 | |
| Hardware · 3 nodos en red heterogénea | cierra la disponibilidad y la redundancia medidas | 2–3 | |
| **Subtotal hardware** | | **6–8** | |
| **TOTAL** | | **16–23** | **2027-03** |

## 3 · Qué mueve más la fecha

| factor | efecto en semanas | por qué |
| --- | ---: | --- |
| Cerrar los tickets de cada ronda (R51) | **−24 a −33** | es la diferencia entre los dos escenarios |
| Tener la segunda máquina | −2 a −3 | el `RTO` medido hoy es de dos procesos en **una** máquina: 2 288 ms, no de red real |
| El hardware de radio (Wi-Fi, BT, móvil de primera) | +2 a +4 si hay que comprarlo | `interfaces_de_primera` no llega a 1,00 sin él |

## 4 · Lo que esta estimación **no** promete

- **No** es un compromiso de fecha: es una estimación con su aritmética, y se puede revisar.
- **No** incluye compras: el coste en dinero está en el [ADR 0061](../adr/0061-hardware-deferred.md)
  como condición B, que decide el titular.
- **No** cuenta los días de puerta: cada `push` corre `verify.sh` completo (~50 min). Con 51 tickets
  y un push por ticket son **42 horas de puerta** solo en esta ronda; por eso los tickets se agrupan
  por fase en un commit atómico.
