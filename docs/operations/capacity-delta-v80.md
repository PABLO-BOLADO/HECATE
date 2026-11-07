# Capacidad y R38: 74,41 % y +2,76 contra `v4.1.0`

- **Fecha:** 2026-11-07
- **Ticket:** T69
- **Reglas:** R11, R38, R67
- **Reproducir:** `python scripts/compute-capacity.py --quiet` · `python scripts/check-capacity-delta.py --json`

## 1 · Los números

| cifra | valor |
| --- | ---: |
| capacidad vigente | **74,41 %** |
| capacidad con umbrales de `v4.1.0` | **67,50 %** |
| línea base (`v4.1.0`) | 64,74 % |
| **delta de sistema (R38)** | **+2,76** |
| mínimo exigido | +2,00 |
| **¿cumple R38?** | **sí** |

## 2 · Por qué la cifra **no** se mueve en esta ronda

**La capacidad no cambia: 74,41 % antes y después.** Y eso es correcto, no una falta de trabajo.

`compute-capacity.py` mide **qué puede hacer el sistema hoy con un comando que lo demuestre**. En esta
ronda:

| pieza nueva | ¿mueve la capacidad? | por qué |
| --- | --- | --- |
| `CellBus` con 5 capas | **no** | no está en el camino de la petición (R8) |
| medidor de 4 ejes | **no** | es un instrumento de medida, no una capacidad del binario |
| 6 reglas y 6 pasos de puerta | **no** | son el freno, no el motor |

**Un instrumento mejor no es una capacidad más.** Subir la cifra porque se ha añadido un medidor sería
exactamente el fraude que R11 persigue: el binario responde lo mismo.

## 3 · R38, medida como manda la regla

R38 **no** se mide ronda a ronda: se mide **contra el último release con sus mismos umbrales**.

| | valor |
| --- | ---: |
| `v4.1.0` con sus umbrales | 64,74 % |
| hoy con **los mismos** umbrales | **67,50 %** |
| delta | **+2,76 ≥ +2,00** → cumple |

**El delta ya absorbe** el −0,89 de R67 (ronda 78) y el −0,11 de los bancos ciegos (ronda 79).

## 4 · Lo que el release **sí** declara

El release es `v4.3.0` por el criterio del enunciado —5 capas y 4 ejes con cifra— y **no** por la
capacidad. Las dos cosas se publican juntas para que nadie lea una subida de versión menor como una
subida de capacidad:

> **`v4.3.0` con la capacidad quieta y R38 cumpliendo por el margen acumulado del ciclo.**

## 5 · Lo que haría subir la capacidad

| ítem | peso | estado | si llegara a 1,00 |
| --- | ---: | ---: | ---: |
| `tareas_compuestas_resueltas` | 0,04 | **0,0287** | +1,13 puntos |
| `tareas_resueltas` | 0,02 | 0,279 | +1,44 puntos |
| `nodos_fisicos` | 0,05 | 0,333 | +3,33 puntos (bloqueado por hardware) |
| `ttft_p50` | 0,05 | 0,720 | +1,40 puntos |

**El ítem compuesto es el que la ronda 81 puede mover**: subiría si el juez distingue y la agregación
mejora. Los otros tres exigen hardware o un motor más rápido.
