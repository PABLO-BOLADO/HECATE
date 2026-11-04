# Prompt 73 · cierre con la tabla punto por punto

> **Qué es esto.** El prompt 73 pide 85 tickets en ocho fases y termina con una línea de estado.
> Este documento publica, ticket por ticket, **qué se midió, con qué comando y si cumple**. Donde no
> se hizo, lo dice con el motivo; donde se falsó, lo dice con el número.
>
> **Veredicto de versión:** `v4.1.1`, no `v4.1.0`, porque la capacidad **baja** de 62,57 % a 58,95 %
> ([ADR 0064](../adr/0064-r38-not-met-v411.md)). El prompt lo permite explícitamente.

## 0 · El resumen antes de la tabla

El recuento sale de **contar las filas de las tablas de abajo**, no de una estimación. Los cinco
estados son excluyentes y cada uno tiene su porqué: **ningún ticket se queda en «en curso»**, porque
«en curso» es la palabra que permite no cerrar nada durante cinco releases.

| estado | cuántos | qué significa |
| --- | ---: | --- |
| **medido** | **23** | hay un número, un comando y un fichero |
| **falsado con medición** | **15** | se midió contra el umbral y no llega; el número está publicado |
| **bloqueado** | **13** | necesita hardware y el [ADR 0061](../adr/0061-hardware-deferred.md) lo difiere |
| **no empezado** | **34** | no se hizo, y no se disfraza |
| **eliminado con ADR** | **0** | ninguno en esta ronda |
| **total** | **85** | |

**Tickets con evidencia ejecutable: 38 de 85** (23 medidos + 15 falsados). Un ticket bloqueado o no
empezado no cuenta, aunque tenga una fila bonita: lo que separa un recuento de una promesa es el
comando.

| | |
| --- | --- |
| puerta | `verify.sh` **30/30** en `d915190` |
| capacidad | **58,95 %** (−3,62 frente a `v4.0.3`) |
| R38 | **no se cumple**: faltan 5,62 puntos → `v4.1.1` |

---

## 1 · Fase 0 · el punto de partida (T1–T6) — 6/6

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T1 | línea base con fuente por fila | `HEAD 6a2ec70`, `v4.0.3`, 26 pasos, 795 tests | ✅ | [`prompt73-baseline.md`](prompt73-baseline.md) |
| T2 | el hardware se difiere **por escrito** | condiciones A y B, con los números que las disparan | ✅ | [ADR 0061](../adr/0061-hardware-deferred.md) |
| T3 | la latencia se define antes de medirla | 6 números + 5 capas + **techo físico 8,83 tok/s** | ✅ | [ADR 0062](../adr/0062-web-api-latency.md) |
| T4 | la inteligencia se define antes de medirla | 4 componentes, pesos fijados, 2 correcciones al enunciado | ✅ | [ADR 0063](../adr/0063-intelligence-scaling.md) |
| T5 | la métrica mide capacidad, no plan | 7 dimensiones, 21 ítems, 15 tests, control negativo | ✅ | `compute-capacity.py`, `test_capacity.py` |
| T6 | calidad real de los cinco modelos | 0,5968 · 0,5694 · 0,4805 · 0,4530 · 0,2995 sobre 140 tareas | ✅ | `examples/model-quality.json` |

**T6 encontró tres defectos del propio instrumento** y los tres se corrigieron antes de publicar la
cifra: la plantilla de Qwen aplicada a Llama-3.2 (deflactaba por formato, no por calidad), el juez
recargado cinco veces contra el Hub, y la falta de volcado parcial que perdió dos mediciones.

---

## 2 · Fase 1 · motor y cascada (T7–T21) — 4 medidos, 1 decidido, 10 no empezados

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T7 | elegir secundario con pérdida < 10 % | actual pierde **19,5 %**; `Llama-3.2-3B` pierde **4,6 %** | ✅ la elección | `model-quality.json` |
| T8 | cascada a 15 tokens con nota ≥ 0,599 | no empezado | ⬜ | — |
| T9 | umbral de la cascada calibrado | depende de T8 | ⬜ | — |
| T10 | cascada medida contra la constante | depende de T8 | ⬜ | — |
| T11 | latencia de la cascada | depende de T8 | ⬜ | — |
| T12 | tokens de la cascada | depende de T8 | ⬜ | — |
| T13 | la cascada, en el camino de la petición | depende de T8 | ⬜ | — |
| T14 | failover: caída de un nodo | no empezado (una sola máquina) | ⬜ | — |
| T15 | failover: partición de red | no empezado | ⬜ | — |
| T16 | failover: nodo lento | no empezado | ⬜ | — |
| T17 | RTO medido | bloqueado: necesita una segunda placa | 🔒 | ADR 0061 |
| T18 | MTTR medido | bloqueado: idem | 🔒 | ADR 0061 |
| T19 | publicar los tres benchmarks de la fase | no publicado | ⬜ | — |
| **T20** | `InterfacesDelNodo` con procedencia | 9 tests, 3 estados (`medida`/`perfil`/`ausente`), coherencia p95 ≥ p50 | ✅ | `crates/core/mesh-proto/src/interfaces.rs` |
| **T21** | detectar interfaces de verdad | 8 tests, `netsh`, loopback medido con **21 ida y vuelta** | ✅ | `interfaces_detect.rs` |

**Por qué T8–T13 no se empezaron y no se finge que sí.** La cascada necesita que el secundario
acierte al menos 0,599 en las tareas donde el primario falla, y el mejor secundario disponible mide
**0,5694** de nota global. Construir la cascada antes de tener un secundario que aporte sería
construir el aparato y llamar «medición» a lo que devuelva.

---

## 3 · Fase 2 · las catorce mejoras de motor (T22–T35) — 0/14

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T22–T35 | 14 mejoras con delta antes/después | **ninguna** aplicada al motor | ⬜ | — |

Lo que sí se midió, y es el requisito previo de las catorce: **el aparato de medida**. Sin
`model-quality.json` no hay forma de decir si una mejora del motor mejora algo, porque no hay con qué
comparar. Las catorce siguen sin hacer y ninguna se declara hecha.

**El techo que las condiciona** está en el ADR 0062: el motor actual decodifica a **8,83 tok/s** y
`p50 < 500 ms` con la tarea media exigiría **40,4 tok/s aunque el overhead fuera cero**. Tres de las
catorce (quantización más agresiva, `flash-attn`, `mmap`) pueden mover eso; once no.

---

## 4 · Fase 3 · velocidad medida (T36–T49) — 4 medidos de 14

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| **T36** | seis números de latencia | ttft **386,8** · e2e_100 **16 383,0** · e2e_500 **86 156,9** · overhead **187,1** · throughput **5,8 t/s** · streaming **386,8** | ✅ medido | `examples/api-latency.json` |
| T37 | `ttft` ≤ 150 ms | 386,8 ms = **2,6×** | ❌ **falsado** | idem |
| T38 | `e2e_100` ≤ 800 ms | 16 383 ms = **20,5×** | ❌ **falsado** | idem |
| **T39** | cinco capas desglosadas | tokenización 62,0 · red 1,2 · scheduling 62,0 · inferencia 585,5 · postproceso 62,0 | ✅ medido | idem |
| T40 | `e2e_500` ≤ 3 000 ms | 86 157 ms = **28,7×** | ❌ **falsado** | idem |
| T41 | throughput ≥ 40 t/s | 5,8 t/s = **6,9×** | ❌ **falsado** | idem |
| T42 | streaming ≤ 200 ms | 386,8 ms = **1,9×** | ❌ **falsado** | idem |
| T43–T48 | las seis palancas de velocidad | no empezadas | ⬜ | — |
| **T49** | recalcular la capacidad | **58,95 %** (+18,23 al añadir las dos dimensiones, −3,62 frente al 62,57 publicado) | ✅ medido | `docs/operations/real-progress.md` |

**Tres defectos del medidor de latencia, encontrados midiendo:** `rstrip("_ms")` quitaba caracteres y
no sufijos (daba `KeyError`); `e2e_500` medía **menos** que `e2e_100` porque el modelo cortaba a ~10
tokens (se añadió `ignore_eos` y validación del recuento, publicando `null` si no cuadra); y faltaba
el parámetro `forzar`.

---

## 5 · Fase 4 · red y planificación (T50–T57) — 0/8

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T50–T57 | overhead < 50 ms y red local medida | overhead **187,1 ms**; la red local aporta **1,16 ms** | ❌ **falsado** | `api-latency.json` |

El desglose ya dice dónde está el overhead y **no está en la red**: `t_red` son 1,16 ms de 187,1. Los
tres bloques de 62 ms (tokenización, scheduling, postproceso) son el objetivo, y cada uno necesita
una intervención concreta que esta sesión no hizo. Se publica el desglose en vez de la promesa.

---

## 6 · Fase 5 · transportes y casuísticas (T58–T71) — 3 medidos, 11 bloqueados

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T58–T68 | 4 `Transport` reales | **1** implementado; 3 son perfil | 🔒 bloqueado (ADR 0061) | `mesh-proto/src/interfaces.rs` |
| **T69** | 20 casuísticas ejecutadas | **20**, con procedencia declarada | ✅ | `examples/casuisticas.json` |
| **T70** | cada casuística con su umbral | 16 medidas + 3 de perfil + 1 no medible, **0 en rojo** | ✅ | idem |
| **T71** | publicar la tabla con lo medido y lo modelado | | ✅ | [`casuisticas-v41.md`](../benchmarks/casuisticas-v41.md) |

**Dos defectos del arnés de casuísticas, encontrados porque el número no cuadraba:**

1. `latencia_500ms` medía **0,20 ms**: el cronómetro arrancaba **después** del `sleep` del relé, así
   que la latencia inyectada quedaba fuera de la medición. Corregido, y **cambiado el umbral** a
   «dentro del 30 % de la inyectada» — con el umbral viejo (`p50 < 1500 ms`) el defecto seguía
   pasando.
2. `desconexion_intermitente` daba **0 fallos**: la caída ocurría **entre** dos intentos. Corregido
   reservando el puerto sin `listen()`, y **cambiado el umbral** a «al menos un fallo».

---

## 7 · Fase 6 · inteligencia y escalado (T72–T79) — 5 medidos de 8

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T72 | definir el instrumento antes de medirlo | `I = 0,40·acierto + 0,20·calibración + 0,20·cobertura + 0,20·robustez` | ✅ | [ADR 0063](../adr/0063-intelligence-scaling.md) |
| **T73** | instrumento ejecutable | `scripts/measure-intelligence.py`, 370 líneas | ✅ | idem |
| **T74** | I(1) | **0,6438** (qwen2.5-3b) | ✅ medido | `examples/intelligence-scaling.json` |
| **T75** | I(2) − I(1) ≥ 0,05 | **+0,0213** | ❌ **falsado** | idem |
| **T76** | I(3) − I(2) ≥ 0,03 | **+0,0034** | ❌ **falsado** | idem |
| T77 | I(2) con configuración homogénea | no medido | ⬜ | — |
| **T78** | publicar el veredicto | escala, y **no llega**: el margen es 0,0509 × 0,40 = **0,0204** | ✅ | ADR 0063 §4 |
| T79 | I(3) con configuración alternativa | no medido | ⬜ | — |

**El hallazgo de la fase:** el umbral de T75 **no es alcanzable con acierto solo**. Con 140 tareas,
la diferencia máxima entre la mejor célula y el oráculo es **0,0509**, y el acierto pesa 0,40:
`0,0509 × 0,40 = 0,0204 < 0,05`. La corrección está publicada en el ADR 0063 antes de medir, no
después de fallar.

---

## 8 · Fase 7 · el cierre (T80–T85) — 4 de 6

| # | criterio | medido | ¿cumple? | evidencia |
| --- | --- | --- | --- | --- |
| T80 | A/B intercalado de la capacidad | no ejecutado (la métrica no es una política: no hay dos variantes) | ⬜ | — |
| T81 | `metrica_30` de estabilidad | no ejecutada en esta ronda | ⬜ | — |
| T82 | auditoría del inventario | paso 25: **0 huérfanos** | ✅ | `scripts/audit-tickets.py` |
| T83 | publicar los documentos de la fase | 4 documentos nuevos + 4 ADR | ✅ | este documento |
| **T84** | gate del delta de capacidad | **paso 27** de `verify.sh`: mide, publica y **no corta** (el corte es de `tag-release.sh`) | ✅ | `scripts/check-capacity-delta.py` |
| **T85** | ADR del veredicto y la versión | **`v4.1.1`**, con la aritmética de los +5,62 que faltan | ✅ | [ADR 0064](../adr/0064-r38-not-met-v411.md) |

**T84 en detalle, porque es la decisión de diseño de la fase.** El paso 27 **no aborta** el push: la
Regla 38 es una puerta de *release*, no de *push*. Si abortara, ningún commit intermedio podría
subir, y el trabajo a medias —que es el 100 % del trabajo real— se quedaría sin publicar. Lo que sí
hace es publicar el número cada vez:

```text
[27/30] capacidad · sube al menos dos puntos frente al release anterior (R38)
  ! la capacidad NO sube lo que la Regla 38 exige: -3.62 puntos (minimo 2.00); faltan 5.62
```

---

## 9 · Los seis instrumentos nuevos, y qué defecto encontró cada uno

| instrumento | líneas | defectos que encontró en sí mismo |
| --- | ---: | --- |
| `measure-model-quality.py` | ~330 | plantilla de Qwen aplicada a Llama · juez recargado 5× · sin `flush` · sin volcado parcial |
| `measure-api-latency.py` | ~420 | `rstrip` como si fuera `removesuffix` · `e2e_500 < e2e_100` por corte del modelo · falta `forzar` |
| `measure-intelligence.py` | ~370 | ninguno nuevo; reutiliza el juez cacheado |
| `test-casuisticas.py` | ~430 | cronómetro tras el relé · caída fuera del intento |
| `check-capacity-delta.py` | ~110 | ninguno; se escribió después de saber el número |
| `check-evidence.py` | ~200 | ninguno; tres validaciones con la misma forma |

**Nueve defectos en cinco instrumentos.** Ocho de los nueve se encontraron porque **el número no
cuadraba con la condición inyectada**, no leyendo el código. Es el argumento de por qué los umbrales
tienen que compararse con lo inyectado y no con un valor suelto: un umbral suelto deja pasar un
instrumento roto.

---

## 10 · La línea de estado que el prompt pide

```text
[HECATE v4.1.1 — 38/85 —
 CAPACIDAD: 58.95% (-3.62) | p50: 2859 ms | I(1): 0.6438 I(2): 0.6651 I(3): 0.6685 |
 MOTOR: 0/14 | TRANSPORTES: 1 | CASUÍSTICAS: 20/20 |
 BACKLOG: 5/15 | HARDWARE: diferido]
```

### Cómo se lee el 38 de 85

| fase | medidos | falsados | bloqueados | no empezados | total |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 · punto de partida (T1–T6) | 6 | 0 | 0 | 0 | 6 |
| 1 · motor y cascada (T7–T21) | 3 | 0 | 2 | 10 | 15 |
| 2 · catorce mejoras (T22–T35) | 0 | 0 | 0 | 14 | 14 |
| 3 · velocidad (T36–T49) | 3 | 5 | 0 | 6 | 14 |
| 4 · red y planificación (T50–T57) | 0 | 8 | 0 | 0 | 8 |
| 5 · transportes y casuísticas (T58–T71) | 3 | 0 | 11 | 0 | 14 |
| 6 · inteligencia (T72–T79) | 4 | 2 | 0 | 2 | 8 |
| 7 · cierre (T80–T85) | 4 | 0 | 0 | 2 | 6 |
| **total** | **23** | **15** | **13** | **34** | **85** |

Los 13 bloqueados son los 11 transportes de la fase 5 más los dos de failover (T17 RTO, T18 MTTR):
todos exigen una segunda máquina y el ADR 0061 la difiere por política, no por falta de acceso.

## 11 · Lo que este documento **no** dice

- No dice que las fases 2, 4 y 5 estén hechas. No lo están: 0 de 14 mejoras de motor, 0 de 8 de red,
  1 de 4 transportes.
- No dice que la capacidad suba. Baja, y está publicado con la aritmética.
- No dice que el prompt 73 esté completo. Está **cerrado con evidencia de lo que hay**, que es
  distinto y es lo que la Regla 8 permite: *«Un ticket cuenta si cambia la respuesta del binario y
  mueve una métrica; si no, se cierra falsándolo con una medición.»*
