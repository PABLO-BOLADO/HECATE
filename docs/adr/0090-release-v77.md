# ADR 0090 · Decisión de release de la ronda 77: **`v4.1.2`**

- **Estado:** aceptado.
- **Fecha:** 2026-11-06
- **Cierra:** la ronda 77 (48 tickets: 40 cerrados, 8 falsados, 0 con ADR).
- **Decide:** que la versión es **`4.1.2`** y no `4.2.0`, y por qué.

## 1 · La tabla que decide

| criterio | exigido | medido | ¿se cumple? |
| --- | --- | --- | --- |
| **R38** · capacidad +2,00 | ≥ 77,97 % | **75,52 %** (−0,45) | **NO** |
| **R59** · veredicto de inteligencia colectiva | `p < 0,05` sobre ≥ 20 tareas | **sí en el banco principal** (7 de 61, `p = 0,0078`); **no en el de validación** (1 de 49, `p = 0,50`) | **condicionado** |
| **R64** · el híbrido gana a A y a B en ≥ 2 de 3 | ≥ 2 dimensiones | **3 de 3** en el banco principal; **pierde el score** en el de validación | **sí, con la advertencia** |
| **R65** · paper con 8 secciones y ≥ 10 referencias | completo | **8 secciones, 13 referencias** | **sí** |
| **R66** · banda 0,70 atacada por causa | causa identificada o propuesta | **causa identificada**: la concatenación resta en 51 de 61 | **sí** |
| **R51** · 48 tickets en estado válido | 0 prohibidos | **40 cerrados, 8 falsados, 0 prohibidos** | **sí** |
| **R50** · la ronda anterior cerró ≥ 85 % | ≥ 85 % | **la 76 cerró 45/45 = 100 %** | **sí** |

**La R38 no se cumple y además la cifra baja.** El nombre de la versión lo decide esa fila: `v4.1.2`.

## 2 · Por qué `v4.1.2` y no `v4.2.0`

La escalera del proyecto está escrita y no se negocia en el momento de emitir:

| versión | cuándo |
| --- | --- |
| **`v4.2.0`** | cuando la R38 se cumple: **+2,00 puntos de capacidad** |
| **`v4.1.2`** | cuando la ronda cierra sus tickets y **no** mueve la capacidad dos puntos |

**La capacidad bajó 0,45 puntos.** Emitir `v4.2.0` afirmaría un avance de producto que no existe: el
binario responde lo mismo o peor. La ronda 76 ya sentó el precedente (`v4.1.1` en vez de `v4.2.0`
porque el delta fue +1,40 y no +2,00); esta ronda es el mismo criterio con la cifra en negativo.

## 3 · Qué entra en el release, con la cifra

### Lo que sí es un avance, y no se mide en capacidad

| qué | cifra | dónde |
| --- | --- | --- |
| **banco compuesto de 40 a 61 tareas** | 84 candidatas → 61 reales | `composite-bank-v77.json` |
| **la banda 0,60 crece y mejora** | 6 de 40 (`p = 0,0156`) → **7 de 61 (`p = 0,0078`)** | `collective-intelligence-v77.md` |
| **banco de validación independiente** | 49 tareas, **no reproduce** (`p = 0,50`) | `collective-intelligence-validation-v77.md` |
| **la causa de la banda 0,70, identificada** | concatenar **resta en 51 de 61** (mediana −0,1619) | `banda-070-causa-v77.md` |
| **la hipótesis del relleno, falsada** | truncar: 7 → 1 de 59 | ídem §5.1 |
| **matriz A/B/C/D completa** | A 0,0000 · B 0,4190 · **C 0,4590** · D 0,0000 | `specialized-vs-multipotential-final.md` |
| **el paper** | 8 secciones, 13 referencias, el resultado negativo dentro | `paper/hecate-v4.2.0-draft.md` |
| **cinco comprobaciones nuevas en la puerta** | R62–R66, pasos 49–53 | `check-rules.py` |

### Lo que empeoró, y se publica

| qué | antes | ahora |
| --- | --- | --- |
| **capacidad** | 75,97 % | **75,52 %** |
| **`ttft`** | 208,4 ms | **222,8 ms** (umbral 210, **incumple**) |
| `throughput` | 10,5 t/s | 9,7 t/s |

## 4 · El veredicto de inteligencia colectiva, escrito como hay que escribirlo

**No es un `sí` limpio, y el ADR 0085 prohíbe convertirlo en uno.**

> **Sí en el banco principal: el tejido resuelve 7 de 61 tareas compuestas y la mejor célula 0,
> con `p = 0,0078` y un control negativo que no lo reproduce (máximo 3 de 20 barajados).**
>
> **No se reproduce en un banco independiente de 49 tareas del mismo pool: 1 de 49, `p = 0,50`, y el
> control negativo alcanza el valor real.**

**La tesis fuerte —«el tejido compone y por eso supera a sus células»— no queda demostrada.** Lo que
queda demostrado es que **existe un banco donde la ventaja aparece con significancia**, que **la
política de concatenación resta en el 84 % de las tareas**, y que **la intuición de especializar
siempre vale 0,0000 con este pool**.

**Y hay una explicación que cubre las tres piezas y no está descartada:** la ganancia puede ser **de
formato** —concatenar dos respuestas de estilo distinto se parece más a una referencia que también son
dos textos distintos—. El banco que la discriminaría cuesta **2–4 h** y está abierto con dueño.

## 5 · Las siete cosas que esta ronda falsó

Un release que solo enumera lo que consiguió es un folleto. Las siete falsaciones son el resultado
más valioso de la ronda:

| # | hipótesis | cifra |
| --- | --- | --- |
| 1 | la ventaja se reproduce en otro banco | **1 de 49, `p = 0,50`** |
| 2 | el pool no alcanza 0,70 | **30 de 122 pasos ≥ 0,70, máximo 1,0000** |
| 3 | el relleno causa el techo (P1) | **truncar empeora: 7 → 1 de 59** |
| 4 | hay que renegociar el umbral de 0,70 | **no procede: no lleva dos rondas en cero** |
| 5 | la capacidad sube 2 puntos | **−0,45** |
| 6 | el híbrido gana también en validación | **−0,0014 de score** |
| 7 | alguna palanca de `ttft` supera el ruido | **ninguna de cinco** |

**Tres de las siete habrían sido fáciles de ocultar** (la 1, la 5 y la 6) y las tres están en el
abstract del paper.
## 6 · Condiciones de la etiqueta

Las cinco de siempre:

1. `bash scripts/verify.sh` en verde con los **53** pasos anunciados y ejecutados.
2. Árbol limpio.
3. `Cargo.toml` / `CHANGELOG.md` / `CITATION.cff` con la misma versión.
4. `origin/main` a la altura.
5. **La R51 satisfecha**: 48 tickets en estado válido.

## 7 · Lo que la ronda 78 tiene que hacer, en orden de valor

| # | trabajo | coste | por qué primero |
| --- | --- | --- | --- |
| 1 | **banco de formato homogéneo** (dos pasos del mismo estilo) | S · 2–4 h | discrimina si la ganancia es composición o formato, y no depende de cambiar nada |
| 2 | **P2 · seleccionar por paso** en vez de concatenar | M · 4–8 h | el cuello está identificado ahí |
| 3 | **más especialistas en el pool** | M · 4–8 h | con uno solo, la comparación A/C no informa |
| 4 | **medir la fiabilidad a fallo** de verdad | M · 4–8 h | es la tercera dimensión de R64 y está aproximada |
| 5 | **resolución del instrumento de latencia** | S | sin ella no hay palanca que medir |

**La banda 0,70 no se renegocia en la 78 salvo que vuelva a dar cero:** el ADR 0085 pide dos rondas
consecutivas en cero y esta dio 1 de 61.
