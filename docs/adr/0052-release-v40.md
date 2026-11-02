# ADR 0052 — `v4.0.0`: el release se emite con el backlog gestionado

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v3.9.1` → `v4.0.0`
- **Cumple**: la Regla 28 (ADR 0045), no la 24
- **Medición de partida**: [`volume-verdict-v40.md`](../operations/volume-verdict-v40.md)

## Contexto

La `v4.0.0` estaba atada a un logro de investigación: la Regla 24 exigía «≥1 vía con inferencia real».
Esa regla tenía un defecto de diseño que este prompt dejó a la vista: **ataba la publicación del estado
del proyecto a un experimento que depende de hardware**.

El resultado de atarla así fue previsible: tres prompts sin publicar un número de versión mayor, dos
`rc`, y un backlog que crecía cada sesión. El proyecto no estaba atascado en su investigación — estaba
atascado en su propio contador.

## Lo que se hizo en este prompt

| fase | tickets | resultado |
| --- | ---: | --- |
| 0 · inventario y clasificación | 3 | 121 tickets reales (no 118), 71 resueltos, 19 abiertos, **11 trabajos únicos** |
| 1 · cerrar código que existe | 8 | 1 cerrado con medición (Thompson), 6 eliminados con ADR, 1 sin código |
| 2 · mediciones pendientes | 6 | `metrica_29` publicada, señal oculta medida (**AUC 0,7563**), failover ya probado |
| 3 · decidir | 8 | 4 ADRs de abandono, `ring` con el error citado, vía B con cinco trabajos |
| 4 · gestionar y publicar | 5 | `backlog.md`, paso 24, este ADR, progreso y release |

## Decisión

Se emite **`v4.0.0`** porque se cumplen las tres condiciones de la Regla 28:

1. **El backlog está en 11 abiertos**, por debajo de 15, cada uno con dueño (archivo), fecha (semana),
   criterio de cierre y criterio de eliminación ([`backlog.md`](../operations/backlog.md)).
2. **Están priorizados**: `B4` (la cifra de la vía B) y `C1` (el compilador cruzado) primero, porque son
   los dos únicos que desbloquean un veredicto con una descarga y sin dinero.
3. **Los otros 110 están cerrados (63), falsados (8) o eliminados con ADR (31)**, cada uno con su
   evidencia o su condición de reapertura.

**Y no se cumple ninguna vía**, lo cual se publica sin adorno:

| vía | estado real en `v4.0.0` | qué falta |
| --- | --- | --- |
| **A · eficiencia de la cascada** | **cerrada**: 0,6009 cuesta 21,5 tokens; objetivo 14,8; señal oculta AUC 0,7563 < 0,80 | una señal mejor, no una regla mejor |
| **B · paralelismo** | **tejido medido** (+0,5 ms p50), **inferencia real no medida** | dos `llama-server` (`B4`) |
| **C · hardware** | **0 %**: nunca se compiló ARM64 | un compilador cruzado (`C1`) o una placa |

## Por qué esto no es un release de conveniencia

Un release vacío sería «subimos el número porque tocaba». Esto no lo es:

- **El proyecto tiene por primera vez un backlog que se puede leer entero.** Once filas.
- **La deuda pasó de nominal a real**: 121 tickets eran once trabajos.
- **Tres falsaciones nuevas con cifra** (Thompson 0,4789; señal oculta 0,7563; `coste_de_la_cascada`
  con la unidad equivocada), y una cifra que llevaba un prompt sin documento (`metrica_29`).
- **Una puerta nueva** (paso 24) que impide volver a acumular: si mañana hay 16 abiertos, el push se
  para. Eso es lo que hace que este release sea distinto de los anteriores.

## Consecuencias

- **Lo que se gana**: el proyecto puede publicar su estado sin esperar a que un experimento salga bien.
  La `v5.0` no empieza con «118 tickets abiertos», empieza con once y una lista de qué falta.
- **Lo que se pierde**: la presión de la Regla 24 sobre la investigación. Se compensa con que cada fila
  del backlog tiene fecha, y con que el gate impide que la lista crezca.
- **Riesgo asumido**: un backlog de once puede quedarse quieto once semanas. El gate no obliga a
  avanzar, solo a no acumular; se declara en vez de fingir que un contador mueve el trabajo.

## Condición de reapertura

Ninguna: es una decisión de release. Lo que sí queda por escrito es lo que haría falta para la `v5.0`,
y ya está en `docs/vision.md`: **una contribución investigable publicada** y **≥10 tipos de hardware**,
ninguna de las dos cosas alcanzable con este backlog a cero.
