# Estimación de trabajo hasta hardware propio — revisada al cerrar la ronda 75

> **R56.** Este documento se publica **al inicio** de cada ronda y se **revisa al final**. Si la
> revisión dice «queda más que la ronda anterior», el release no se emite hasta explicar por qué.
>
> **Ronda de esta revisión: 75.** Fecha: 2026-11-05.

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
| Ronda 75 (esta) · baseline, reglas, ADRs, cierre de pendientes | 51 tickets, de los que esta sesión cierra la Fase 0 | 3–4 | 2026-12-01 |
| Ronda 76 · corrección de perfiles (R53) y frontera de Pareto (R52) | T11–T21 | 2–3 | 2026-12-20 |
| Ronda 77 · `E1` (cuarto y quinto transporte) y velocidad | T22–T33 | 2–3 | 2027-01-10 |
| Ronda 78 · especializado vs multipotencial (R54) y `R(N)` | T34–T41 | 2–3 | 2027-01-31 |
| Ronda 79 · estabilización y release | T42–T51 | 1–2 | 2027-02-14 |
| **Subtotal software** | | **10–15** | |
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
