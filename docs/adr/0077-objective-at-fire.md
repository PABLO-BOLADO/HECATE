# ADR 0077 · El objetivo, a fuego

- **Estado:** aceptado, **vinculante**. Se lee antes que cualquier otro documento.
- **Fecha:** 2026-11-06
- **Cumple:** R0 del prompt 76.
- **Consecuencia si se contradice:** la ronda se detiene y se reporta. No hay excepción.

## 1 · La definición

> **HECATE es un organismo pluricelular de IAs locales autónomas. Cada nodo es una célula con su
> propia IA adaptada a su hardware. Cada célula tiene un ROL —especializada, multipotencial o de
> reserva—, como en la naturaleza, donde hay neuronas, células musculares y células madre. Cuando las
> células se interconectan forman un tejido que resuelve lo que ninguna célula individual puede
> resolver. Esa propiedad emergente es la INTELIGENCIA COLECTIVA. Es el descubrimiento del proyecto y
> su razón de existir.**

## 2 · Las tres piezas, simultáneas e insustituibles

| pieza | qué significa | cómo se verifica |
| --- | --- | --- |
| **Autonomía celular** | cada nodo decide, procesa y responde con su propia IA y su propio hardware | `InterfacesDelNodo` completo por nodo; `/health` publica identidad y rol |
| **Heterogeneidad de roles** | las células no son iguales: `Specialist(niche)`, `Multipotential`, `Reserve`, **reclasificables** por tarea | cada célula declara su rol en `expert-profiles`; `roles-heterogeneos-v76.md` mide el híbrido |
| **Emergencia** | el tejido resuelve tareas del **banco compuesto** que ninguna célula resuelve con `score ≥ 0,60` | `collective-intelligence-v76.md` con test binomial |

**Quitar cualquiera de las tres y esto deja de ser HECATE:**

- sin autonomía → **orquestador**;
- sin heterogeneidad → **ensemble** (todos iguales, se promedia);
- sin emergencia → **router** (elige una célula, no compone).

## 3 · Lo que NO es, con el sistema que lo haría

| sistema | qué hace | por qué no es esto |
| --- | --- | --- |
| Router de LLMs (RouteLLM, FrugalGPT) | elige **una** célula por petición | no hay tejido; el resto de células no participa |
| Ensemble (voting, stacking) | promedia predicciones | reduce varianza, no compone capacidades |
| Mixture of Experts | especialización **fija** por capa | no hay células autónomas ni roles dinámicos |
| Multi-agent (AutoGen, CrewAI) | coordinación con **conductor** | es orquestación: hay alguien que reparte |
| Federated learning | entrena modelos juntos | mismo modelo en todos; no hay roles |

## 4 · Lo que SÍ es, y es lo único que nadie ha demostrado

> **Componer células heterogéneas autónomas con roles especializados y multipotenciales, sin
> conductor, para que el tejido resuelva tareas que ninguna célula puede.**

La diferencia con un router es que el router **elige** y el tejido **compone**. La diferencia con un
ensemble es que el ensemble **promedia iguales** y el tejido **asigna roles distintos**. La diferencia
con MoE es que MoE tiene la especialización **fijada en el entrenamiento** y aquí se declara **y se
reclasifica por tarea**.

## 5 · Cómo se verifica que el proyecto no se ha desviado

**Toda afirmación del tipo «el organismo funciona» debe ir acompañada de la cifra de tareas compuestas
donde el tejido resuelve y la mejor célula no.** Si esa cifra es **0** y no hay un ADR que explique el
cuello con medición, el producto **no existe como ente distinto de un router**.

Esta es la regla que impide el autoengaño que ya ocurrió una vez: en el prompt 75 se publicó «el
organismo está en la frontera de Pareto» —que era verdad— y la cobertura real era **cero**. Las dos
cosas se publicaron juntas, pero la primera era la que se leía. **Aquí el número obligatorio es el
que puede ser cero.**

## 6 · Las dos visiones

**Corto plazo (`v4.2.0`, 3 meses):**

- el tejido resuelve **≥5 tareas de un banco compuesto de ≥20** que ninguna célula individual resuelve;
- `ttft < 150 ms`;
- `wifi.rs` cerrado (`interfaces_de_primera` = 1,000);
- capacidad ≥ 75,16 %.

**Largo plazo (`v5.0`, 12–24 meses):** organismo como **infraestructura de inferencia heterogénea**,
con ≥10 tipos de hardware, ≥4 transportes por nodo, **auto-organización sin coordinador central**,
inteligencia colectiva medida y publicada, y **una contribución investigable sobre la emergencia de
roles heterogéneos**.

## 7 · Condiciones de reapertura de este ADR

Este documento **no se reescribe**. Se reabre, con un ADR nuevo que lo cite, si ocurre una de estas
tres cosas:

1. **Cambia el pool de modelos** de forma que un solo modelo gane en las siete categorías sin discusión.
2. **Aparece un tipo de célula nuevo** que el enum `RolDeCelula` no pueda expresar.
3. **La emergencia se demuestra con un instrumento mejor** y el criterio de `p < 0,05` sobre ≥20 tareas
   deja de ser el adecuado.

Mientras no ocurra ninguna, el objetivo es el de §1 y no se negocia.
