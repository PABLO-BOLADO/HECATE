# Línea base · azar entre las dos mejores células

> **Este documento existe porque el 15 % de especialización no tenía contra qué compararse.**
> `arXiv:2610.02762` (*Dynamic LLM Routers are Often Misguided*, Wang et al., 2026) mide seis
> routers comerciales en 14 configuraciones y encuentra que **ninguno supera a un router que elige al
> azar entre dos modelos bien elegidos al mismo coste**. Es el baseline que faltaba.
>
> Medido con `cargo test -p hecate_node --test four_metrics metrica_5 -- --nocapture`.
> Fuente: `examples/emergence-raw-v2.json`, 840 respuestas reales, 140 tareas × 6 células.
> **No se llama a ningún modelo.**

---

## Las dos mejores células, por puntuación media

| Célula | Puntuación media sobre 140 tareas |
| --- | --- |
| `llama-3.2-3b` | **0,5918** |
| `qwen2.5-3b` | 0,5130 |

---

## El número

| Política | Puntuación media | Diferencia |
| --- | --- | --- |
| Siempre `llama-3.2-3b` | **0,5918** | — (referencia) |
| **Azar entre las dos mejores** | **0,5696** | −0,0222 |
| **Router actual (utilidad)** | **0,4926** | **−0,0992** |

## Conclusión obligatoria

**El router actual NO supera al azar entre las dos mejores células: pierde por 0,0770 de puntuación
media.**

Y no sólo eso: **también pierde contra la política trivial de usar siempre `llama-3.2-3b`**, por
0,0992. El clasificador léxico de `Requisitos::estimar` elige células que puntúan peor que no elegir
ninguna.

Es exactamente lo que predice `arXiv:2610.02762`. Uno de sus cuatro patrones patológicos es
*`semantic matching`* — enrutar por el tema de la consulta en lugar de por su dificultad — y
`estimar()` cuenta palabras clave por dimensión: es *semantic matching* en estado puro.

---

## Controles, y por qué el primero da 16,4 % y no 50 %

| Control | Resultado |
| --- | --- |
| El azar eligió la mejor de las dos | **23 de 140 (16,4 %)** |
| Tareas donde las dos mejores **empatan** | **96 de 140 (68,6 %)** |
| De las 44 tareas sin empate, el azar eligió la mejor | **23 (52,3 %)** |

El ticket esperaba ≈50 % en el primer control. Da 16,4 % porque **en 96 de las 140 tareas las dos
mejores células sacan exactamente la misma puntuación**, y ahí «cuál es mejor» no está definido. El
control hace su trabajo en las 44 tareas donde sí lo está: 52,3 %, que es lo que debe dar un
generador uniforme. **Sin separar los empates, el 16,4 % se leería como un generador roto.**

## Control sobre tareas con mejor célula clara (Δ ≥ 0,1)

| Política | Clava la mejor | De |
| --- | --- | --- |
| Router actual (utilidad) | 6 | 40 (**15,0 %**) |
| Azar entre las dos mejores | 11 | 40 (**27,5 %**) |

Sobre las tareas donde hay una respuesta claramente mejor, **el azar acierta casi el doble que el
router**. La cifra del 15 % publicada en v3.5.1 y v3.6.0 se reproduce exactamente, lo que confirma
que el instrumento no ha cambiado: lo que cambia es que ahora tiene un rival.

---

## Qué implica

1. **No hay que "mejorar" el clasificador: hay que dejar de usarlo como criterio principal.** Tres
   releases de mejoras léxicas han llevado la especialización de 15 % a 35 % (neutralizando el
   coste) y a un techo oráculo de 37,5 %, que es **igual** a la célula constante. Este documento
   añade el dato que faltaba: el punto de partida real no es 0 %, es **56,96 % (el azar)**.
2. **La política de utilidad es un lastre medido, no una hipótesis.** En su único uso de producción
   —`cell_failover.rs`, elegir reemplazo cuando una célula cae— el reemplazo lo elige esta misma
   función. Un reemplazo al azar sería peor *como failover* aunque mejor *como selección por
   consulta*, así que **este documento no autoriza a sustituirla por azar**; ver Ticket 6 del reporte.
3. **La comparación honesta para v3.7.0 es contra 0,5918 y contra 0,5696**, no contra 0,4926.
