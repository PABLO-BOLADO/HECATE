# ADR 0101 · El objetivo v4: la pregunta pasa de «cuánto» a «si es real»

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R0 · R57 · R59 · R75
- **Sustituye en la práctica:** el [ADR 0091](0091-objective-v3.md) sigue vigente en la definición y
  **este ADR le añade la condición que faltaba**: la construcción de los bancos.

## 1 · La definición, sin cambios

**HECATE es un organismo pluricelular de IAs locales autónomas con roles heterogéneos cuya
interconexión produce inteligencia colectiva emergente: el tejido resuelve lo que ninguna célula
puede.**

Tres piezas simultáneas, y las tres siguen siendo obligatorias:

| pieza | verificación |
| --- | --- |
| **autonomía celular** | `InterfacesDelNodo` completo por nodo; `/health` con identidad, rol y transporte |
| **roles heterogéneos** | `Specialist{niche}` / `Multipotential` / `Reserve`, decididos por el tejido **por tarea** |
| **emergencia** | banco compuesto con `celula_sola_puede` medido y test binomial **en dos bancos ciegos** |

**El tejido vive en el intersticio y en la suma.** Sin autonomía → orquestador. Sin heterogeneidad →
ensemble. Sin emergencia → router. Las tres o no es HECATE.

## 2 · Lo que cambia: el estado del efecto, medido

El [ADR 0091](0091-objective-v3.md) declaró el objetivo v3 y **el efecto no se ha reproducido**. El
registro completo, con las correcciones del baseline de esta ronda:

| medición | N | tejido | célula | `p` | ¿reproduce? |
| --- | ---: | ---: | ---: | ---: | --- |
| P76, banco 1 | 40 | 6 | 0 | 0,0156 | — (primera) |
| P77, banco 2 **ampliado** | 61 | 7 | 0 | 0,0078 | sí, entre ampliados |
| P77, banco 2 **validación** | 49 | 1 | 0 | 0,5000 | **no** |
| P78, P2 ampliado | 76 | 11 | 0 | 0,00049 | sí, entre ampliados |
| P78, P2 validación | 68 | 0 | 0 | 1,0000 | **no** |
| P78, P1 validación | 49 | 1 | 0 | 0,5000 | **no** (idéntico a P77-val) |

**Tres precisiones que el enunciado de la ronda no hacía y este ADR fija:**

1. **`P78 P1 validación` es la misma medición que `P77 validación`** —mismo banco, misma formulación,
   mismas tareas de origen—. **No es una replicación independiente** y no se cuenta como tal.
2. **P3 y P4 nunca se midieron en validación.** El `2 de 76` que circula como «P4 val» es P4 sobre el
   banco **ampliado**.
3. Por tanto, en rigor hay **un** banco de validación, medido con **dos** reglas de puntuación, y las
   dos veces sin efecto.

## 3 · La pregunta abierta, y por qué es la única que importa

> **¿El efecto es real, frágil, o artefacto de la construcción del banco?**

**Y hay una hipótesis concreta, medida en el baseline de esta ronda, que hay que poner a prueba antes
de creer cualquiera de las tres respuestas:**

**H1 · artefacto de umbral y de tarea de origen.** Las 7 ganadoras del banco de 61:

- puntúan **0,6099 – 0,7493** mientras la mejor célula puntúa **0,4948 – 0,5923**;
- usan **todas** la tarea de origen **número 3** de su categoría (y dos, la 5);
- y el efecto **desaparece** en cuanto el umbral baja de 0,60 a 0,575 (`p` de 0,0078 a 0,363) o a 0,55
  (la célula sola gana **43 a 34**).

**El banco de validación usa las tareas 7-11, así que por construcción no puede contener una tarea 3.**
Eso explica el fallo de reproducción sin necesidad de ninguna otra teoría.

**Este ADR no declara H1 cierta.** La declara **falsable**, que es lo que R12 exige: si H1 es cierta,
dos bancos construidos **ciegamente** desde fuentes neutrales no reproducirán el efecto; si es falsa,
lo reproducirán.

## 4 · Lo que NO es HECATE

Orquestador · router · ensemble · MoE de especialización fija · framework multi-agente con conductor.
**Un sistema que elige bien entre células sin que la combinación produzca nada nuevo es un router con
buen marketing**, y este proyecto no publica eso como emergencia.

## 5 · Condiciones de reapertura de la afirmación fuerte

La afirmación «el organismo supera a su mejor célula» **solo se puede publicar** si:

1. `p < 0,05` en **dos bancos construidos ciega e independientemente** (R72), cada uno con la potencia
   declarada por adelantado (R73);
2. el **control negativo barajado no alcanza** el valor real en ninguno de los dos;
3. el efecto **no depende del umbral**: se sostiene al moverlo (el análisis de sensibilidad se
   publica al lado).

**Si falla cualquiera de las tres, la afirmación no se publica.** Se publica lo que sí haya: la cifra,
la causa probable y el veredicto `frágil` o `artefacto` (R75).

## Verificación

`python scripts/check-rules.py --solo-veredicto` (paso 62 de `verify.sh`) exige que
`docs/benchmarks/veredicto-v79.md` declare uno de los tres veredictos con sus cifras. Y
`--solo-ciego` exige que los bancos estén sellados antes de medirse.
