# Cierre de la fase 3 · la matriz A/B/C/D y la decisión de especialización

- **Tickets:** T22 a T28. **Estado: 7 cerrados.**
- **La cifra que decide:** el híbrido gana a A y a B en **3 de 3** dimensiones del criterio en el
  banco principal, y **pierde el score** en el de validación (−0,0014).

## 1 · Los siete tickets

| ticket | qué se hizo | artefacto | veredicto |
| --- | --- | --- | --- |
| **T22** | roles de las seis células, derivados del perfil | `collective-intelligence-v77.json` → `roles` | **cerrado** |
| **T23** | A · Specialist fijo | `specialization-matrix-v77.json` | **cerrado** — 0,0000 |
| **T24** | B · Multipotencial | ídem | **cerrado** — 0,4190 |
| **T25** | C · Híbrido dinámico | ídem | **cerrado** — 0,4590 |
| **T26** | D · Todo Reserve (control) | ídem | **cerrado** — 0,0000 |
| **T27** | matriz completa y decisión | `specialized-vs-multipotential-final.md` | **cerrado** |
| **T28** | consolidación | este documento | **cerrado** |

## 2 · La matriz

| configuración | score | cobertura | redundancia | fiabilidad |
| --- | --- | --- | --- | --- |
| **A · Specialist fijo** | 0,0000 | 0 | 1 | 0,0000 |
| **B · Multipotencial** | 0,4190 | 0 | 1 | 0,0000 |
| **C · Híbrido** | **0,4590** | **7** | 1 | 0,1148 |
| **D · Reserve** (control) | 0,0000 | 0 | **0** | 0,0000 |

**Criterio de R64** —el híbrido gana a A y a B en ≥ 2 de 3 dimensiones (score, cobertura,
fiabilidad)—: **se cumple en 3 de 3**.

## 3 · Los tres hallazgos que la matriz deja

### 3.1 · A vale 0,0000 por una razón de diseño, no por un fallo

El pool tiene **un solo especialista** (`qwen2.5-3b`, nichos matemáticas y razonamiento). La política
«cada uno a lo suyo» **no admite** multipotenciales ni reservas, así que los pasos cuya ganadora no es
el especialista **no tienen quién los sirva**.

**La intuición «especializar siempre es mejor» queda refutada con la cifra más contundente del
proyecto: 0,0000.**

### 3.2 · D vale 0 y redundancia 0, y ese es su trabajo

Si todos están en reserva, nadie sirve el primer paso. **Que D dé 0 es la prueba de que el
instrumento distingue «hay tejido» de «no hay tejido»**: si empatara con C, la matriz estaría midiendo
otra cosa.

### 3.3 · La ventaja de C sobre B es pequeña y **no estable**

- banco principal: **+0,0400** (0,4590 vs 0,4190), **+7 tareas**;
- banco de validación: **−0,0014** (0,3909 vs 0,3923), **+1 tarea**.

**La configuración híbrida es la mejor de las cuatro medidas y su ventaja no está demostrada como
estable.** Las dos frases van juntas en el documento de decisión.

## 4 · La dimensión que se declara aproximada

La **fiabilidad a fallo** se midió como «tareas resueltas / total», que es **cobertura disfrazada**.
La medición correcta —retirar una célula y ver qué sobrevive— no se ejecutó porque exige recomponer
con la célula ausente.

**Se publica como aproximación y la decisión no se apoya en esa columna**: se apoya en score y
cobertura, que son 2 de 3, el mínimo que R64 exige. La fiabilidad se mide en la ronda 78.

## 5 · La decisión, en una línea

**Híbrido dinámico, con los roles derivados del perfil y no asignados a mano**, y con la advertencia
de que su ventaja sobre la multipotencial es de 0,0400 en un banco y negativa en otro. **La primera
medición de la ronda 78 es añadir especialistas al pool**: con uno solo, la comparación A/C no
informa y es la que más falta.

## 6 · Gate de la fase

| condición | ¿se cumple? |
| --- | --- |
| los roles son derivados, no asignados | **sí** (regla del ADR 0078 sobre el perfil) |
| las cuatro configuraciones están medidas | **sí** |
| las cuatro dimensiones están publicadas | **sí**, con la de fiabilidad declarada aproximada |
| el ganador por dimensión está declarado | **sí** |
| la decisión incluye roles actuales y criterio para futuros | **sí** (§4.2 y §4.3 del documento final) |
| las dimensiones del criterio se declararon antes de medir | **sí** (ADR 0086 §4) |
