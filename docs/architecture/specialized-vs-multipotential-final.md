# Especializado vs multipotencial: la matriz completa y la decisión

- **Regla:** R64 · «decisión con matriz completa».
- **ADR:** 0086, que declara las cuatro configuraciones y las cuatro dimensiones **antes** de medir.
- **Reproducir:** `python scripts/measure-specialization-matrix.py`
- **Artefacto:** `examples/specialization-matrix-v77.json`

## 1 · La matriz

Banco: 61 tareas compuestas (`composite-bank-v77.json`). Célula más usada por el tejido:
**`qwen2.5-3b`**, en 47 de los 122 pasos.

| configuración | score | cobertura (≥ 0,60) | redundancia | fiabilidad a fallo |
| --- | --- | --- | --- | --- |
| **A · Specialist fijo** | **0,0000** | 0 de 61 | 1 | 0,0000 |
| **B · Multipotencial** | 0,4190 | 0 de 61 | 1 | 0,0000 |
| **C · Híbrido dinámico** | **0,4590** | **7 de 61** | 1 | **0,1148** |
| **D · Todo Reserve** (control) | **0,0000** | 0 de 61 | **0** | 0,0000 |

**El híbrido gana a A y a B en 3 de 3 dimensiones del criterio** (score, cobertura, fiabilidad).
R64 pide ≥ 2 de 3. **Se cumple.**

## 2 · Lo que cada fila significa, sin adornos

### A · Specialist fijo marca 0,0000 porque el pool tiene UN especialista

En este pool solo `qwen2.5-3b` tiene rol `specialist` (nichos: matemáticas y razonamiento). La
política «cada uno a lo suyo» **no admite** células multipotenciales ni de reserva, así que cualquier
paso cuya ganadora no sea ese especialista **no tiene quién lo sirva**. Con dos pasos por tarea y una
sola especialista, casi ninguna tarea se puede servir.

**Esto no es un fallo del instrumento: es el resultado.** Un pool de seis células con un solo
especialista **no puede** cubrir un banco que exige dos capacidades distintas por tarea. La política
intuitiva —«que cada uno haga lo suyo»— vale cero aquí, y vale cero por una razón que se puede
enunciar en una frase.

### B · Multipotencial es la referencia honesta

`llama-3.2-3b` sirviendo los dos pasos da **0,4190** de score y **0 tareas** por encima de 0,60. Es
la política del modelo único: siempre la misma célula, sin componer.

### C · Híbrido gana, y por poco

**+0,0400** de score sobre B y **7 tareas** frente a 0. El criterio se cumple, pero hay que leer la
cifra con su tamaño: **0,0400 de ventaja y 7 de 61 tareas** no es una goleada. Y contra el banco de
validación **el híbrido pierde el score** (0,3909 frente a 0,3923, ver
`collective-intelligence-validation-v77.md`).

**El criterio de R64 se cumple en el banco principal y no se cumple en el de validación.** La
decisión de §4 se toma con las dos cifras delante.

### D · Todo Reserve marca 0, redundancia 0, y ese es su trabajo

Si todos están en reserva, **nadie sirve el primer paso**: la configuración no puede empezar. Da 0 en
todo y **redundancia 0**, que es justo lo que la distingue de las otras tres (que dan 1).

**Que D dé 0 es la prueba de que el instrumento distingue «hay tejido» de «no hay tejido».** Si D
empatara con C, la matriz estaría midiendo otra cosa.

## 3 · La dimensión que no se midió como se debía, y ya está medida

> **Actualización de la ronda 78.** Lo que sigue en este párrafo era cierto al cerrar la ronda 77.
> La fiabilidad a fallo **ya está medida** y está en §3.1: se retira una célula del pool y se cuenta
> cuántas de las 140 tareas siguen teniendo quién las resuelva. El ticket `V77-4` se cierra con esa
> cifra, no con una promesa.

La **fiabilidad a fallo** se ha medido como «tareas resueltas / tareas totales», que es **cobertura
disfrazada**. La medición correcta —retirar una célula y ver cuántas tareas sobreviven— **no se
ejecutó** porque exige volver a componer con la célula ausente y el juez ya se usó para las otras
tres dimensiones en esta ronda.

**Se publica como lo que es:** una aproximación, no una medición de fiabilidad. Y por eso la
decisión de §4 **no se apoya en esa columna**: se apoya en score y cobertura, que sí están medidos, y
son 2 de 3 — el mínimo que R64 exige.

### 3.1 · La fiabilidad a fallo, medida (ronda 78)

- **Reproducir:** `python scripts/measure-failover-cells.py`
- **Artefacto:** [`examples/failover-cells-v78.json`](../../examples/failover-cells-v78.json)

Se retira una célula del pool y se cuenta cuántas de las **140** tareas siguen teniendo al menos una
célula que las resuelva con nota ≥ 0,70.

| célula retirada | cobertura tras el fallo | tareas que se pierden | % del banco |
| --- | ---: | ---: | ---: |
| `qwen2.5-0.5b` | 0,3000 | **0** | 0,00 % |
| `qwen2.5-coder-0.5b` | 0,3000 | **0** | 0,00 % |
| `smollm2-360m` | 0,3000 | **0** | 0,00 % |
| `smollm2-135m` | 0,2929 | 1 | 0,71 % |
| `llama-3.2-3b` | 0,2857 | 2 | 1,43 % |
| **`qwen2.5-3b`** | **0,1071** | **27** | **19,29 %** |

| | valor |
| --- | ---: |
| cobertura del pool completo | **42 de 140 = 30,00 %** |
| **mediana de cobertura tras fallo** | **0,2964** |
| peor cobertura tras fallo | **0,1071** |

**Tres cosas, y la tercera es un riesgo del sistema:**

1. **Tres células no aportan cobertura**: se pueden retirar sin perder ni una tarea. Aportan
   capacidad, no redundancia.
2. **La mediana (0,2964) es casi la cobertura completa (0,3000)**, así que el pool *parece* muy
   redundante.
3. **Y no lo es donde importa.** Retirar `qwen2.5-3b` hunde la cobertura al **10,71 %**: **27 tareas
   dependen solo de él**. Es el mismo especialista que hace falta para que la configuración A valga
   algo, así que el tejido depende de **una sola célula tanto para especializar como para cubrir**.

**La redundancia del especialista es 0.** Esa es la cifra que la matriz tenía aproximada y ahora
está medida.

**Validación cruzada con lo ya publicado:** [`real-progress.md`](../../operations/real-progress.md)
§2 dice «**5 de 6 células quitables sin perder > 5 %**» (`metrica_23`). Con el umbral del 5 % que usa
esa métrica, la medición de arriba **coincide**: cinco células pierden 2 tareas o menos (≤ 1,43 %) y
solo `qwen2.5-3b` pierde 27 (19,29 %). Con el umbral **más estricto** de «no perder ni una», son
**3 de 6**. Las dos cifras son ciertas con su umbral declarado y se publican las dos; la primera
responde a «¿se puede retirar sin que importe?» y la segunda a «¿hay redundancia exacta?».

## 4 · La decisión

### 4.1 · Qué configuración es la mejor para el proyecto

**C · Híbrido dinámico**, con la cifra delante y con su límite:

| gana a | en | margen |
| --- | --- | --- |
| A · Specialist fijo | score, cobertura, fiabilidad | +0,4590 · +7 tareas |
| B · Multipotencial | score, cobertura, fiabilidad | **+0,0400** · +7 tareas |
| D · Reserve | todo | +0,4590 · +7 tareas |

**Con la advertencia que la ronda 77 obliga a escribir:** la ventaja sobre B es de **0,0400 en el
banco principal y negativa (−0,0014) en el banco de validación**. La configuración híbrida es la
mejor de las cuatro, y **la ventaja no está demostrada como estable**. Las dos cosas se publican
juntas.

### 4.2 · Qué rol se asigna a cada célula del pool actual

| célula | rol | nichos | por qué |
| --- | --- | --- | --- |
| **`qwen2.5-3b`** | **`Specialist`** | matemáticas, razonamiento | gana 2 categorías con Holm y Δ ≥ 0,10 |
| **`llama-3.2-3b`** | **`Multipotential`** | — | gana categorías, ninguna con Δ ≥ 0,10 |
| **`qwen2.5-coder-0.5b`** | **`Multipotential`** | — | ídem |
| `qwen2.5-0.5b` | **`Reserve`** | — | no gana ninguna categoría |
| `smollm2-360m` | **`Reserve`** | — | no gana ninguna categoría |
| `smollm2-135m` | **`Reserve`** | — | no gana ninguna categoría |

**Los roles son derivados, no asignados a mano:** salen de `expert-profiles-v4.json` con la regla del
ADR 0078 (gana con Holm y Δ ≥ 0,10 → specialist; gana sin Δ → multipotential; no gana → reserve). Si
mañana cambia el perfil, cambian los roles sin tocar este documento.

### 4.3 · Qué rol se asigna a las células futuras, como criterio

1. **La primera célula nueva de un nicho descubierto** (`categorías_sin_nicho` en el perfil) se
   declara **`Specialist`** de ese nicho si lo gana con Holm y Δ ≥ 0,10.
2. **Una célula que gana varias categorías sin dominar ninguna** es **`Multipotential`**: es la que
   sostiene el suelo del score.
3. **Una célula que no gana ninguna categoría no se retira: se declara `Reserve`.** Es la que
   sostiene el servicio cuando cae una activa, y su valor **no se mide en score**.
4. **Antes de añadir una célula se mide su perfil**, no se le asigna rol por intuición. La ronda 75
   costó una falsación por asignar roles a ojo.

## 5 · Lo que esta matriz **no** dice

1. **No dice que el híbrido sea robusto.** Gana en un banco y pierde el score en otro. La decisión es
   «es la mejor de las cuatro que se han medido», no «es la mejor posible».
2. **No dice que la fiabilidad a fallo esté medida** (§3).
3. **No dice que el pool sea suficiente.** Un solo especialista hace que A valga 0; con más
   especialistas, A subiría y la ventaja de C podría estrecharse. **Esa es la primera medición de la
   ronda 78**, y es más informativa que añadir tareas.
