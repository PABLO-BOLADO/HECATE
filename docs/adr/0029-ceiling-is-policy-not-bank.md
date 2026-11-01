# ADR 0029 · El techo no es del banco: es de la política

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - el **margen de +0,1240** sobre la constante. El margen real es **+0,0509**, porque la constante correcta es `qwen2.5-3b` y no `llama-3.2-3b`; ver `docs/benchmarks/policy-confidence-intervals-v2.md`.
>
> `docs/adr/0029-ceiling-is-policy-not-bank.md`


- **Estado:** aceptado
- **Fecha:** 2026-10-31
- **Sustituye en parte a:** ADR 0028 («la siguiente fase», Opción A)
- **Revierte una conclusión de:** ADR 0027 y `docs/research/10-deep-research-2026-Q4.md`

---

## Contexto

El ADR 0027 concluyó que la especialización del organismo estaba en un techo: con **requisitos
oráculo** —saber exactamente qué pide la tarea— la especialización llegaba a **37,5 %**, exactamente
igual que la política trivial de usar siempre la misma célula. De ahí se siguió que el techo era del
banco y que insistir en el enrutado era gastar recursos en una palanca muerta.

El deep research del prompt 52 reforzó esa lectura con tres papers de octubre de 2026 que parecían
predecirla:

- `arXiv:2610.02762` — ningún router comercial supera al azar entre dos modelos bien elegidos.
- `arXiv:2610.31428` — un predictor sólo bate al baseline si añade capacidad significativa.
- `arXiv:2610.23249` — la autoconfianza es azar (AUC 0,510) en razonamiento.

El prompt 53 midió tres cosas que ningún release había medido. **Las tres cambian la conclusión.**

---

## Lo medido

Sobre `examples/emergence-raw-v2.json`: 840 respuestas reales de `llama-server`, 140 tareas × 6
células. Juez de contención de palabras clave, el mismo de todas las mediciones anteriores.

| Medición | Número | Documento |
| --- | --- | --- |
| Política trivial: siempre `llama-3.2-3b` | **0,5918** | `docs/benchmarks/baseline-random.md` |
| Azar entre las dos mejores células | **0,5696** | idem |
| **Router actual (utilidad)** | **0,4926** | idem |
| **Oráculo (mejor célula por tarea)** | **0,7158** | `docs/benchmarks/oracle-router.md` |
| AUC de autoconfianza, agregado | 0,812 | `docs/benchmarks/confidence-auc.md` |
| **AUC de autoconfianza, intra-tarea** | **0,757** | idem |
| Confianza (política simulada) | 0,5521 | `docs/benchmarks/confidence-router.md` |
| Clopper–Pearson vs calibrada (α = 0,25) | 76,5 % vs 66,7 %, 17 vs 9 aceptadas | `docs/benchmarks/clopper-pearson.md` |

---

## Decisión

**1. El techo es de la política, no del banco.**

El oráculo llega a **0,7158** frente a **0,5918** de la mejor constante: **+0,1240 de margen**, más
del doble del umbral de 0,05 que el ticket 3 fijó para distinguir «techo del banco» de «techo de la
política». En **38 de 140 tareas** alguna célula bate a `llama-3.2-3b`. Hay margen y es medible.

La razón por la que el ADR 0027 no lo vio: midió el oráculo con la vara equivocada. **Requisitos
oráculo no es elección oráculo.** Saber perfectamente qué pide la tarea no sirve si después la
función de reparto elige mal; y el 37,5 % era la precisión sobre tareas con mejor célula clara, un
instrumento distinto de la puntuación media. Comparar el 100 % tautológico del oráculo de elección
con el 37,5 % del oráculo de requisitos habría sido un error de categoría, y por eso
`oracle-router.md` los separa explícitamente.

**2. El router de utilidad es peor que no enrutar, y se queda como está por ahora.**

0,4926 el router, 0,5918 no enrutar, 0,5696 el azar entre dos. **Pierde contra las dos
alternativas triviales.** Confirma `arXiv:2610.02762` en nuestro banco: el clasificador léxico es
*semantic matching*, uno de los cuatro patrones que ese paper identifica como patológicos.

**No se sustituye por azar** aunque el criterio literal del ticket 6 lo permita, por tres razones:

- El azar (0,5696) sigue perdiendo contra la constante (0,5918): sería cambiar un router malo por
  otro menos malo que continúa rindiendo por debajo de no hacer nada.
- `repartir_con_politica` **no está cableado al camino de peticiones**; su único uso es
  `cell_failover.rs`, donde elegir un reemplazo al azar empeoraría el failover en lugar de mejorarlo.
- La regla de no desviación del encargo prohíbe añadir reglas de reparto en este ciclo.

Queda registrado como **deuda medida**: la política de utilidad es un lastre en selección por
consulta, y su reserva en `elige()` es código muerto (`confidence-router.md` lo demuestra: cambiarla
da 0,4926 idéntico).

**3. La confianza es una palanca real, pero no alcanza para desplegarla.**

El AUC intra-tarea de **0,757** contradice el 0,510 que `arXiv:2610.23249` mide para razonamiento, y
se publica la contradicción en lugar de citar el paper como confirmación. Pero al simular la política
resulta **0,5521**: gana 10 puntos exactos al router actual —el mínimo que el ticket 5 exigía— y
**pierde contra la constante y contra el azar**. No se implementa.

**4. `CascadaClopperPearson` se adopta como decisor disponible, no por defecto.**

Es el único cambio de esta versión que no depende de una apuesta, y cumple las dos condiciones del
ticket. Acepta 17 de 420 muestras: es la herramienta que dice cuánto se puede **demostrar**, y sobre
este banco la respuesta es «poco».

---

## Condición de reapertura

Esta decisión se reabre si ocurre **cualquiera** de estas cosas:

1. **El juez cambia.** Con contención de palabras clave, una respuesta larga sube puntuación *y*
   confianza. Parte del AUC de 0,757 y del margen de +0,1240 puede ser verborrea, y **este
   instrumento no puede distinguirlo**. Un juez que no premie la longitud es el requisito previo
   para evaluar cualquier política nueva.
2. **Aparece una política que bata 0,5918.** El listón no es el router actual (0,4926), es la
   célula constante. Superar al peor candidato no es superar.
3. **Se añaden células con perfiles divergentes.** Con seis células cuyas puntuaciones empatan en 96
   de 140 tareas, el margen disponible está limitado por el roster.

---

## Lo que este ADR se niega a decir

- **No dice que el organismo esté roto.** Dice que su capa de selección no aporta y que el banco
  tiene margen que esa capa no captura.
- **No dice que el deep research se equivocara.** Los tres papers describen bien el fenómeno; lo que
  se corrige es la inferencia «luego el techo es del banco», que era nuestra, no de ellos.
- **No promete que la confianza vaya a funcionar** cuando el juez mejore. Dice que no se puede saber
  con el juez actual, que es distinto de saber que no funciona.

---

## Referencias

- `docs/benchmarks/baseline-random.md` · ticket 1
- `docs/benchmarks/confidence-auc.md` · ticket 2
- `docs/benchmarks/oracle-router.md` · ticket 3
- `docs/benchmarks/confidence-router.md` · ticket 5
- `docs/benchmarks/clopper-pearson.md` · ticket 4
- `docs/research/10-deep-research-2026-Q4.md` · los papers y su nivel de lectura
- ADR 0027 (la restauración) y ADR 0028 (la siguiente fase)
