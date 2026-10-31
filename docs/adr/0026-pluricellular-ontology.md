# ADR 0026 · HECATE es un organismo pluricelular; el orquestador es un órgano

- **Estado:** aceptado como ontología, **en observación** como afirmación de emergencia. Dos
  mediciones negativas; queda una antes de revertir (ver [ADR 0026.bis](0026-bis-pluricellular-ontology-v2.md))
- **Fecha:** 2026-10-31
- **Fase:** sin tag de release; el trabajo vive en `[Unreleased]`
- **Sustituye la ontología de:** [ADR 0025](0025-ncm-final-decision.md) (no su contenido)
- **No implementa:** un ADR decide. Las piezas que lo hacen comprobable están en §Consecuencias

## Contexto

El [ADR 0025](0025-ncm-final-decision.md) tomó una decisión **correcta técnicamente** y la escribió con
una ontología **insuficiente**. Decidió, con cuatro celdas medidas, que la NCM no genera lenguaje y
que el sistema es «un orquestador de LLMs con la NCM como compresor de bytes». La decisión sobre la
NCM se sostiene y este ADR **no la reabre**: sigue siendo un compresor y su reapertura está donde
estaba.

Lo que no se sostiene es la conclusión de identidad. «Orquestador de LLMs» describe **una función del
plano de control** —repartir una petición entre modelos— y la presentó como si fuera el producto
entero. Es el error de llamar «pulmón» a un animal porque respira.

El síntoma que lo delató está en cómo se justificó cada ticket de la ronda anterior: **todos** se
midieron con un benchmark de enrutado (arrepentimiento, calidad por coste). Cuando la única métrica
que se mide es la del router, todo acaba pareciendo un router. No fue un error de ejecución: fue la
ontología filtrándose al criterio de aceptación.

### Lo que el sistema ya hace y un router no haría

| Pieza existente | Qué hace | Por qué no es «enrutar» |
| --- | --- | --- |
| `plan_swarm` + `redundancy_map` | despliega `n` copias de un modelo partido por capas | no elige entre modelos: **construye** topologías |
| `growth_decision` (FSENNL) | decide `Replicate` / `ExtendDepth` / `AddExpert` al llegar un nodo | el sistema **cambia de forma** con el hardware |
| Telomerase + `merge_payloads` | fusiona LoRA de varios nodos con informe por tarea | el conjunto **produce** un artefacto que ninguno produjo |
| `NcmAdaptiveHarness` | el nodo decide su profundidad según su presupuesto | la célula **se adapta a sí misma** |
| `HostResourceGuard` | el nodo se pausa si el host está cargado | la célula **cede el host a su usuario** |

Un router no hace ninguna de esas cinco cosas. Un **organismo** sí: se despliega, crece, fusiona lo
que aprende, se adapta a su hardware y cede recursos. La palabra «orquestador» no cubre eso, y usarla
como identidad hace que el trabajo que ya existe parezca accesorio.

## Decisión

**HECATE es un organismo pluricelular de IAs locales.** Cuatro afirmaciones, cada una comprobable:

1. **La célula es el nodo.** Un nodo es autosuficiente: sirve, decide, se adapta y sobrevive sin el
   resto del organismo. Un nodo solo **no es un organismo incompleto**: es una célula viva.
2. **El tejido es la coordinación entre células.** Lo que hoy se llama «plano de control» es el
   **tejido**: la malla que hace que células independientes se comporten como una unidad sin
   renunciar a serlo. `PeerReliability`, `ExpertCatalog` y `TissueTopology` son **órganos** del
   tejido, no «el router».
3. **Un órgano es una combinación, no una pieza.** Ningún órgano de este sistema es una sola
   estructura: `ConformalCascade` sola no garantiza nada, porque necesita un catálogo que diga quién
   es más capaz; `ODAR` solo no ordena, porque necesita un estimador que diga qué se ha observado.
   **La unidad de diseño es la combinación**, y cada cambio debe nombrar cuál.
4. **La propiedad emergente se mide o no existe.** «Más nodos, más inteligencia» es una hipótesis, no
   un axioma. El prompt 46 ya midió que el enjambre es **más ancho, no más listo**, y esa medición se
   hizo **sin** las piezas que este ADR autoriza. La pregunta vuelve a estar abierta y con un
   protocolo: una célula contra dos contra cuatro, con perfiles distintos, y la comparación
   `conjunto con órganos > mejor célula` en calidad **o** igual calidad con menos de la mitad del
   coste.

### Lo que este ADR cambia y lo que no

| | Antes (ADR 0025) | Ahora (ADR 0026) |
| --- | --- | --- |
| Qué es HECATE | un orquestador de LLMs | un organismo pluricelular |
| Qué es el router | el producto | **un órgano** del tejido |
| Qué es la NCM | un compresor de bytes | **igual** — no se reabre como generador |
| Cómo se acepta un ticket | «mejora el enrutado» | «qué combinación, y qué propiedad produce» |
| Qué pasa si no emerge nada | no estaba previsto | se revierte a la ontología del ADR 0025 |

**La NCM no se toca aquí.** Sigue cerrada como generador y su papel de compresor se somete a una
medición que faltaba —contra `zstd`— porque un cierre sin comparación con el estándar es una
afirmación, no un hecho.

## Consecuencias

- **Todo ticket futuro tiene que nombrar su combinación y su propiedad emergente.** Un cambio que
  sólo diga «el router elige mejor» se rechaza por incompleto, no por malo: puede ser correcto y no
  ser un órgano.
- **`docs/benchmarks/emergence.md` es la prueba del ADR**, no un anexo. Si el conjunto con órganos no
  supera a la mejor célula en calidad **ni** iguala con la mitad del coste, el ADR 0026 queda **en
  observación** y la versión se publica como `v3.6.2`, sin tag de release menor.
- **El ADR 0025 sigue siendo válido como decisión sobre la NCM.** Lo que se sustituye es su frase de
  identidad, no sus números. Citar el 0025 para justificar que «HECATE es un orquestador» deja de ser
  una lectura correcta.
- **`README.md` y `docs/targets.md`** pasan a describir el organismo; la palabra «orquestador» queda
  donde describe una función (hay una, y es real), nunca como definición del producto.

## Resultado de la primera medición

La comparación se hizo (ticket 11 del prompt 47) y **no dio emergencia**: A 0,4287 · B 0,4337 · C
0,4337 sobre 50 tareas, todas a 822 ms de `p50`. La condición de esta §Consecuencias se cumple, así que
**el ADR queda en observación y la versión se publica como `v3.6.2`**, sin tag de release menor.
Lo importante es **por qué**, porque decide qué hacer después: `1 de 50` tareas admitía más de una
célula candidata. El reparto elige `qwen2.5-0.5b` en 49 de 50 porque en razonamiento sólo esa célula
llega al mínimo de 0,40 que exige `Requisitos::estimar`, y la cascada escaló `0/50` porque no había a
dónde subir. **No es evidencia contra la ontología**: es un banco de pruebas sin heterogeneidad. La
condición de reapertura por «el organismo estorba» **no** se activó — C no rinde peor que A.

Lo que hace falta para volver a medirlo no es más código: es un tejido donde las células difieran lo
suficiente como para que el reparto tenga dos opciones en la mayoría de las tareas, y un separador de
confianza mejor que `exp(media logprob)` de modelos de 0,5 B. Ver
[`docs/benchmarks/emergence.md`](../benchmarks/emergence.md) §4.1 y §4.2.

## Resultado de la segunda medición — **condición de reapertura 2 cumplida**

El prompt 48 cambió las condiciones (cinco células de 135 M a 3 B, 140 tareas con las cuatro
dimensiones, exploración ε-greedy) y volvió a medir. El resultado **empeoró**:

| Configuración | Nota | p50 | Tokens | Escaladas |
| --- | --- | --- | --- | --- |
| A una célula | **0,4267** | 2 201 ms | 33,7 | 0/70 |
| B reparto | **0,4267** | 2 201 ms | 33,7 | 0/70 |
| B+cascada | 0,4145 | 2 514 ms | 37,0 | 11/70 |
| **C organismo** | **0,4157** | 2 514 ms | 36,8 | 11/70 |

**`C < A`, así que la segunda condición de reapertura de este ADR se ha cumplido.** La cascada empeora
5 de 11 escaladas con un delta medio de **−0,0773** por escalada.

Pero la lectura precisa —y es la que decide qué se hace— es que **el fallo está en un órgano, no en la
hipótesis**: el reparto empata con A, los posteriores no cambiaron nada, la exploración no se ejerció,
y **ninguna pieza añadida en el prompt 48 ha empeorado nada**. La regresión viene de la cascada
conformal, calibrada sobre una confianza que el ticket 6 ya midió como mala.

**Decisión:** la cascada se desactiva por omisión y esta ontología **sigue en observación por una
medición más**. Si la tercera vuelve a salir negativa **sin** la cascada, se revierte al ADR 0025. Todo
el razonamiento, las palancas concretas para el prompt 49 y las alternativas descartadas están en
[ADR 0026.bis](0026-bis-pluricellular-ontology-v2.md); los datos, en
[`docs/benchmarks/emergence-v2.md`](../benchmarks/emergence-v2.md).

## Alternativas consideradas

| Alternativa | Por qué no |
| --- | --- |
| Mantener «orquestador de LLMs» | Describe una función del plano de control como si fuera el producto, y ya ha hecho que tres rondas seguidas se justifiquen con la métrica del router |
| Borrar el ADR 0025 y reescribirlo | Sus cuatro celdas medidas son correctas y su condición de reapertura está bien puesta. Sustituir el contenido sería tirar la medición con la metáfora |
| Declarar la emergencia sin medirla | Es exactamente lo que este ADR prohíbe. La visión no es un resultado |
| Añadir piezas nuevas en vez de combinarlas | Añadir una sexta estructura al tejido no demuestra que el tejido sea más que la suma. La prueba está en la **combinación** de las que ya hay |

## Condición de reapertura

Este ADR se revierte a la ontología del ADR 0025 si, tras **tres versiones menores** con órganos
completos (especialización, homeostasis, garantía y memoria), la comparación de
[`docs/benchmarks/emergence.md`](../benchmarks/emergence.md) sigue sin dar `conjunto > mejor célula` en
calidad **ni** igualdad con la mitad del coste.

Se reabre antes, sin esperar tres versiones, si una célula concreta demuestra que **el organismo le
estorba**: es decir, si el conjunto rinde peor que la mejor célula sola. Eso no sería un fallo de
medición, sería evidencia contra la hipótesis.
