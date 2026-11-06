# ADR 0084 · El objetivo, a fuego, con las dos naturalezas del tejido (v2)

- **Estado:** aceptado, **vinculante**. Se lee antes que cualquier otro documento, incluido el
  ADR 0077 al que **sustituye sin contradecirlo**.
- **Fecha:** 2026-11-06
- **Cumple:** R0 del prompt 77 y R62 (la doble naturaleza).
- **Consecuencia si se contradice:** la ronda se detiene y se reporta. No hay excepción.
- **Qué añade sobre el 0077:** el 0077 dijo que el tejido *emerge*; este dice **dónde** vive lo que
  emerge, y convierte esa distinción en una columna obligatoria de la medición.

## 1 · La definición, sin ambigüedad

> **HECATE es un organismo pluricelular de IAs locales autónomas, cada una adaptada a su hardware,
> cada una con su propio rol —especializada, multipotencial o de reserva—, que al interconectarse
> forman un tejido cuya inteligencia colectiva es mayor que la de cualquiera de sus células por
> separado.**
>
> **El tejido vive simultáneamente en dos lugares:** en el **intersticio** (lo que emerge de la
> coordinación: composición de roles, consenso, disponibilidad, redundancia, transporte múltiple) y
> en la **suma** (la unión de lo que cada célula aporta: cobertura, conocimiento distribuido,
> capacidad de resolución).
>
> **Ninguna de las dos por separado es suficiente.** Sin autonomía celular es un orquestador; sin
> heterogeneidad de roles es un ensemble; sin emergencia es un router. **La combinación de las tres
> es lo que hace a HECATE distinto.**

## 2 · Las tres piezas, simultáneas e insustituibles

| pieza | qué significa | cómo se verifica |
| --- | --- | --- |
| **Autonomía celular local** | cada nodo decide, procesa y responde con su propia IA y su hardware | `InterfacesDelNodo` completo por nodo; `/health` publica identidad, rol y transporte |
| **Roles heterogéneos** | `Specialist { niche }`, `Multipotential`, `Reserve`; el tejido **decide** qué rol activar por tarea | cada célula declara su rol; se mide `roles_activados \| score \| éxito` contra A, B y D |
| **Inteligencia colectiva emergente** | el tejido resuelve tareas del banco compuesto que **ninguna célula** resuelve con `score ≥ 0,60` | banco compuesto con `requires` y `celula_sola_puede` medido; test binomial |

**Quitar cualquiera de las tres y esto deja de ser HECATE:**

- sin autonomía → **orquestador** (hay un conductor que decide por las células);
- sin heterogeneidad → **ensemble** (todas iguales, se promedia la salida);
- sin emergencia → **router** (elige una célula y devuelve su respuesta; no compone).

## 3 · La doble naturaleza, y por qué es una regla y no una metáfora

El término viene de la histología: un tejido tiene **células** y tiene **matriz extracelular**. Lo
que el tejido hace no se explica solo por las células ni solo por la matriz. La ronda 75 midió el
tejido **como si solo fuera intersticio** (routing previo a la respuesta) y lo falsó: −0,1605. La
conclusión correcta no era «el tejido no existe», era **«el instrumento medía la mitad del tejido»**.

Por eso la R62 exige que **cada dimensión del informe declare cuánto viene del intersticio y cuánto
de la suma**:

| dimensión | aportación del intersticio | aportación de la suma |
| --- | --- | --- |
| **Score** | composición dinámica de roles | células que aportan su parte |
| **Cobertura** | qué tareas resuelve el tejido | qué tareas resuelven las células |
| **Redundancia** | failover, consenso, reserva | especialistas en cada nicho |
| **Disponibilidad** | transportes, reconexión, health | nodos activos |
| **Fiabilidad a fallo** | health + failover + consenso | reserva activa |

**Sin las dos columnas no se puede saber cuál está fallando**, y atribuir al intersticio un fallo
que es de la suma es exactamente el error que costó la ronda 75.

## 4 · Lo que NO es HECATE

Orquestador de LLMs · router de modelos · ensemble · Mixture of Experts con especialización fija ·
framework multi-agente con conductor. **Los cinco comparten una propiedad:** la decisión de qué
célula responde y la respuesta misma están separadas por un componente que **no es una célula**.

## 5 · Cómo se verifica que no se desvía

Toda afirmación sobre «el organismo funciona» **tiene que incluir la cifra del banco compuesto con
su test**. Una frase sin esa cifra no es una afirmación del proyecto; es otra cosa.

- `python scripts/check-rules.py --solo-objetivo` → las tres piezas declaradas.
- `python scripts/check-rules.py --solo-doble-naturaleza` → las dos columnas por dimensión (R62).
- `python scripts/check-rules.py --solo-colectiva` → el banco y sus `requires`.

## 6 · Por qué esto es ground-breaking y no una variante

| sistema | qué elige | qué compone | ¿mide la emergencia? |
| --- | --- | --- | --- |
| RouteLLM / FrugalGPT | un modelo por consulta | nada | no |
| Mixture of Experts | experto fijo por token | suma ponderada de logits | no (la especialización es fija y entrenada) |
| ensemble / voto | todos | agregación de salidas | no (no hay roles distintos) |
| framework multi-agente | un conductor | reparto de subtareas | no (hay un conductor: es un orquestador) |
| **HECATE** | **el tejido, por tarea, con roles heterogéneos** | **composición de células autónomas** | **sí: 6 de 40 frente a 0 de 40, `p = 0,0156`** |

La diferencia no es de grado. Los cuatro primeros **no tienen un banco donde la respuesta del
conjunto pueda ser distinta de la de su mejor parte**; el quinto sí, y por eso puede publicar la
cifra.

## 7 · Condición de reapertura

Este ADR se reabre **solo** si aparece una medición que muestre que las tareas del banco compuesto
las resuelve una célula sola con `score ≥ 0,60` — es decir, si `celula_sola_puede` deja de ser
`false` en la mayoría del banco. En ese caso la emergencia medida sería un artefacto del banco y no
del tejido, y habría que decirlo.

Lo que **no** reabre este ADR: que la banda 0,70 siga en cero. Eso es un resultado, y la R63 lo
trata como tal (se ataca la causa, y tras dos rondas se renegocia).
