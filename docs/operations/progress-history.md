# Histórico de la cifra de progreso, y por qué dejó de subir

> Ticket T1 del prompt 72. Las cifras tal como se publicaron, con el commit que las introdujo y el
> cambio concreto que las movió. Sirve para juzgar la métrica anterior antes de sustituirla.

## 1 · Las cifras, una por commit

| commit | fecha | cifra publicada | qué cambió respecto de la anterior |
| --- | --- | ---: | --- |
| `c3e0198` | 2026-11-01 | **37,56 %** | primera cifra con evidencia y fuente por fila |
| `e1afc4e` | 2026-11-02 | **37,06 %** | `routing` 15 → 10: «la política que corre es una constante» |
| `942973d` | 2026-11-02 | **36,56 %** | `routing` 10 → 5: «línea cerrada por ADR 0043» |
| `b13dc3c` | 2026-11-02 | 36,56 % | sin cambio (el paso 24 entra en la puerta) |
| `2a80697` | 2026-11-02 | 36,56 % | sin cambio (release `v4.0.1`) |
| `9e4549b` | 2026-11-02 | 36,56 % | sin cambio (release `v4.0.2`) |

**Tres valores distintos, no seis.** El enunciado del prompt 72 lista seis releases con 37,56 / 37,06 /
37,06 / 36,56 / 36,56 / 36,56. En git `v3.9.0` y `v3.9.1` comparten el mismo documento, así que la
cifra se repite sin volver a medirse. La corrección no cambia el diagnóstico.

## 2 · Lo que sí pasó en el proyecto entre esas cifras

En los mismos seis releases el proyecto **añadió capacidad medible** que la cifra no registró:

| añadido | evidencia |
| --- | --- |
| el juez por embeddings pasó a estar activo en el camino de la petición | +10,68 pts y −51,3 % de tokens (`metrica_24`) |
| el inventario de tickets con verificador ejecutable | 151 tickets, **0 huérfanos**, paso 25 |
| el backlog gestionado | paso 24, ≤15 abiertos con dueño y fecha |
| la vía B medida con inferencia real por primera vez | p50 2 186 ms, −4,7 % (falsada) |
| el cross-compile ARM64 roto con `zig` | binario de 7 247 808 B, `e_machine=0xb7` |
| la vía D medida | pérdida 11,12 % (falla el umbral) |
| el `pre-push` instalado | la puerta pasó a ejecutarse de verdad |

Siete capacidades nuevas, ninguna de las cuales movió la cifra hacia arriba, porque la cifra **no mira
lo que el sistema puede hacer**: mira si el plan original se cumplió.

## 3 · La comprobación que cierra el caso

Si la cifra midiera capacidad, la vía D medida con inferencia real (que convirtió una suposición en
una medición) habría subido algo. No subió nada.

Si midiera plan, la única forma de subir sería que las hipótesis del plan fueran ciertas — y las
cuatro vías se falsaron o bloquearon. **La cifra solo podía bajar.** Se comportó exactamente como
estaba diseñada para comportarse.

Eso cierra el diagnóstico: no es una racha. Es el instrumento.
