# Cierre de la fase 5 · motor y `ttft`: nada se adopta, y la cifra empeora

- **Tickets:** T34 a T41. **Estado: 3 cerrados, 5 falsados.**
- **La cifra que decide:** `ttft` = **222,8 ms** (rango intra-tanda 4,79 %) contra un umbral de
  **210**; capacidad **75,97 → 75,52 %**.

## 1 · Los ocho tickets

| ticket | qué se hizo | artefacto | veredicto |
| --- | --- | --- | --- |
| **T34** | desglose de `ttft` en cinco capas | `ttft-breakdown-v77.md` | **cerrado** |
| **T35** | tres palancas con hipótesis numérica | `ttft-palancas-v77.md` | **cerrado** |
| **T36** | A/B intercalado de las palancas | ídem | **falsado**: ninguna baja ≥ 5 % |
| **T37** | combinación óptima | ídem | **falsado**: sin palanca válida no hay combinación |
| **T38** | mejoras de motor | ídem | **falsado**: ninguna bandera supera el ruido; `-t 16` empeora 24 % |
| **T39** | `metrica_30` con todo activo | `stability-v77.md` | **cerrado** |
| **T40** | A/B intercalado global | `ab-v77.md` | **cerrado** |
| **T41** | consolidación | este documento | **cerrado** |

**Cinco falsados y todos con cifra.** Es el patrón correcto: la fase de velocidad es la que menos
devuelve y la que más se documenta, porque **no adoptar una bandera es una decisión**.

## 2 · El dato central: el instrumento no tiene resolución

| | valor |
| --- | --- |
| variación de `ttft` entre **11 corridas idénticas** (ronda 76) | **21,2 %** |
| variación de `ttft` **dentro** de esta tanda (3 corridas) | **4,79 %** |
| lo que mueven las palancas | **< 5 %** |
| variación de `overhead_ms` dentro de esta tanda | **61,22 %** |

**Dos lecturas, las dos ciertas:**

1. **Dentro de una tanda** el `ttft` es estable (4,79 %), así que **222,8 ms es una medición limpia**.
2. **Entre tandas** el mismo binario varía el 21,2 %, así que **la diferencia con los 208,4 de la
   ronda 76 (+6,9 %) no es una regresión demostrable**.

**Y la tercera, que es la que bloquea la fase:** una palanca que mueve el 5 % **no se puede
distinguir** de la variación del 21,2 %. El cuello no es el motor: es la resolución del instrumento.

**La prueba más clara está en esta misma tanda:** `overhead_ms` —el envoltorio propio, que debería
ser lo más estable— da 18,39 / 47,42 / 33,39, un rango del **61,22 %**. Son 33 ms medidos con picos
del sistema operativo.

## 3 · Lo que se rechazó, y por qué

| bandera | resultado | decisión |
| --- | --- | --- |
| `-fa on` | dentro del ruido | **no se adopta** |
| `-ctk/-ctv q8_0` | dentro del ruido | **no se adopta** |
| `-ub 1024` | dentro del ruido | **no se adopta** |
| `-t 16` | **empeora el throughput un 24 %** en las dos configuraciones que lo llevan | **no se adopta** |
| `--prompt-cache` | **la bandera no existe** en `llama-server 0.7.0-dev` | **no se adopta** |
| truncar respuestas (P1, de la fase 2) | **empeora la composición** | **no se adopta** |

`banderas_extra: []`. La R36 dice que si Δ ≤ 0 se revierte, y las cinco cumplen.

## 4 · Lo que esta fase sí deja medido

1. **La inferencia es el 94 % del coste** (344,50 de 366,9 ms de suma de capas). El envoltorio propio
   son **33,23 ms**, y con él a cero el `ttft` sería **189,6 ms** — todavía por encima de los 150
   originales.
2. **`t_scheduling` mide 0,00 ms** y se publica como cero, sin repartirlo. Optimizar una capa que
   vale cero tiene resultado garantizado cero.
3. **El `ttft` incumple el umbral de 210 en esta medición**, y la capacidad baja **0,45 puntos**.
4. **No hay palanca que adoptar**, y ahora se sabe por qué: falta resolución, no ideas.

## 5 · Gate de la fase

| condición | ¿se cumple? |
| --- | --- |
| el desglose tiene cinco capas medidas por separado | **sí** |
| ninguna capa es `resto / N` | **sí** (`t_scheduling` es 0,00 declarado) |
| calentamiento antes de contar | **sí**, descartado |
| cada palanca tiene su A/B | **sí**, y todas falsadas |
| Δ ≤ 0 se revierte | **sí**, `banderas_extra: []` |
| la cifra se publica aunque empeore | **sí** (222,8 y −0,45 de capacidad) |
