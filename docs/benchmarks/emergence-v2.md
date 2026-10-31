# El organismo, segunda medición: cinco células heterogéneas, 140 tareas, cuatro dimensiones

> **Esta medición también salió negativa.** La tercera, con calibración, está en
> [`emergence-v3.md`](emergence-v3.md), y es la que fija el estado actual. Este documento se conserva
> porque registra el resultado que motivó el tercer intento, y porque sus tablas son la línea base
> contra la que se mide el efecto de las tres palancas.
>
> Tickets 8 y 9 del prompt 48. Análisis: `crates/core/hecate-node/tests/emergence.rs`
> (`el_organismo_con_cinco_celulas_heterogeneas_da_el_veredicto_publicado`). Instrumento:
> `scripts/measure-emergence.py`. Datos crudos:
> [`examples/emergence-raw-v2.json`](../../examples/emergence-raw-v2.json) (700 filas: 5 células ×
> 140 tareas).
>
> El prompt 47 midió el organismo con tres modelos sub-1B y 100 tareas, y salió negativo. Se
> identificaron cuatro causas y este experimento cambia las condiciones para atacarlas: cinco
> células de 135 M a 3 B, 140 tareas con las cuatro dimensiones del perfil cubiertas, y exploración
> ε-greedy con semilla reproducible.

## 1. Las condiciones, comprobadas

| Condición | Prompt 47 | Prompt 48 |
| --- | --- | --- |
| Células | 3, todas sub-1B | **5**, de 135 M a 3 B |
| Tareas | 100 | **140** |
| Dimensiones del banco | 3 de 4 (0 de depuración, 0 de herramientas) | **4 de 4** (20 de cada) |
| Exploración | no existía | **ε-greedy**, ε₀ = 0,1, semilla `4820261031` |
| Tareas con más de una candidata (razonamiento) | **1** por tarea | **2** por tarea |
| Tareas con más de una candidata (código) | 1-3 | **2-5** |

La heterogeneidad se consiguió de verdad: `qwen2.5-3b` gana razonamiento con **0,80** frente a 0,40,
y `smollm2-360m` gana código con 0,72. Ver [`expert-profiles-v2.md`](expert-profiles-v2.md).

## 2. Los perfiles usados

| Célula | razonamiento | código | depuración | herramientas | p50 (hoy) |
| --- | --- | --- | --- | --- | --- |
| `qwen2.5-0.5b` | **0,400** | 0,582 | **0,467** | 0,800 | 1 997 ms |
| `qwen2.5-coder-0.5b` | 0,200 | 0,589 | 0,383 | 0,600 | 2 039 ms |
| `smollm2-360m` | 0,200 | **0,722** | 0,200 | 0,800 | 2 877 ms |
| `qwen2.5-3b` | **0,800** | 0,684 | 0,250 | 0,700 | 2 867 ms |
| `smollm2-135m` | 0,000 | 0,616 | 0,050 | 0,200 | 8 834 ms |

Umbral de la cascada: **0,4793** (`alpha = 0,10`, 30 muestras correctas de la célula más barata).

## 3. El resultado: **NO CUMPLE**, y ahora C es **peor** que A

Sobre las 70 tareas impares:

| Configuración | Nota | p50 | Media | Tokens | Escaladas | Modelos distintos |
| --- | --- | --- | --- | --- | --- | --- |
| **A** una célula | **0,4267** | 2 201 ms | 3 221 ms | 33,7 | 0/70 | 1 |
| **B** reparto | **0,4267** | 2 201 ms | 3 221 ms | 33,7 | 0/70 | **1** |
| **B+cascada** | 0,4145 | 2 514 ms | 3 907 ms | 37,0 | **11/70** | 2 |
| **C** organismo | 0,4157 | 2 514 ms | 4 158 ms | 36,8 | **11/70** | 3 |

Ni `C > B ≥ A` (C es **menor** que B y A), ni `C = A` a mitad de coste (C gasta **más** tokens y
**más** tiempo). **La segunda oportunidad del ADR 0026 se cierra también en negativo.**

## 4. Por qué: la escalada perjudica, y está medido

El diagnóstico decisivo, tarea a tarea, sobre las 11 en las que la cascada escaló:

```text
escaladas 11: mejoran 1, empeoran 5, iguales 5, delta medio -0,0773
LA ESCALADA PERJUDICA: empeora en 5 tareas y solo mejora en 1.
```

**Escalar baja la nota.** Cuando la célula barata no llega al umbral de confianza, la cascada sube a
una más cara, y la más cara contesta **peor** en cinco de once casos. El delta medio es **−0,0773**:
cada escalada cuesta, de media, 7,7 puntos de contención.

Y `B = A` exactamente porque **el reparto elige la misma célula en las 70 tareas** (1 modelo distinto):

```text
matematicas       elige [qwen2.5-0.5b ×10]
codigo            elige [qwen2.5-0.5b ×10]
conocimiento      elige [qwen2.5-0.5b ×10]
creatividad       elige [qwen2.5-0.5b ×10]
razonamiento      elige [qwen2.5-0.5b ×10]
depuracion        elige [qwen2.5-0.5b ×10]
uso_herramientas  elige [qwen2.5-0.5b ×10]
```

## 5. Las cuatro causas del prompt 47, una por una

| Causa identificada | ¿Se atacó? | ¿Se resolvió? |
| --- | --- | --- |
| 1. Modelos demasiado similares | **Sí** — cinco células, 135 M a 3 B | **Sí como heterogeneidad, no como efecto.** Ver §5.1 |
| 2. Router determinista | **Sí** — ε-greedy + plan por confianza | **No se ejerció**: 0 exploraciones en 10 decisiones |
| 3. Banco sin depuración ni herramientas | **Sí** — 40 tareas nuevas | **Sí**, y reveló que la depuración casi no tiene cobertura |
| 4. Confianza que no separa | **No** — no se puede arreglar sin otro motor | **Sigue rota**, y ahora con daño medido |

### 5.1 La quinta causa, que este experimento destapa

Con **cinco células heterogéneas** el reparto sigue eligiendo **una**. No es por falta de perfiles
distintos: es porque `shortfall_matching` elige **la más barata que cumple**, y con un umbral de 0,40
medir 0,40 y medir 0,80 son **lo mismo a efectos de la decisión**.

```text
razonamiento: exige 0,40 con margen 0,05
  qwen2.5-0.5b   0,40   1 997 ms   <- cumple, y es la barata
  qwen2.5-3b     0,80   2 867 ms   <- cumple, y es un 44 % más cara
```

El 3B, que dobla la calidad en la única dimensión donde es el mejor, **no se elige ni una vez**. Detalle
en [`shortfall-heterogeneous.md`](shortfall-heterogeneous.md).

**La regla de decisión colapsa la heterogeneidad.** Es la pieza que el prompt 47 no había identificado
y la que este prompt tampoco pedía tocar.

### Una nota sobre las latencias, porque hay dos medidas y no son iguales

`expert-profiles-v2.md` mide el 3B en **12 748 ms** y este volcado en **2 867 ms**. No es una
contradicción: la primera medida es de una sesión con arranque en frío y contención, y la segunda es la
mediana de 140 peticiones seguidas. **Las dos están declaradas con su método** y no se mezclan: el
reparto usa la de hoy, que es la que ordena el coste.

Y la diferencia **importa para la conclusión**: con 2 867 ms, el 3B cuesta un 44 % más y da el doble de
calidad, así que una regla de **utilidad por coste** sí lo elegiría:

```text
qwen2.5-0.5b   0,40 / 1 997 ms = 20,0 · 10⁻⁵
qwen2.5-3b     0,80 / 2 867 ms = 27,9 · 10⁻⁵   <- ganaría
```

Es decir: **no es que la heterogeneidad no sirva, es que `shortfall_matching` no la mira.** Con la
latencia de la primera sesión (12 748 ms) ni siquiera una regla de utilidad lo elegiría (6,3 · 10⁻⁵),
y eso muestra lo frágil que es concluir sobre latencias de una sola sesión.

### 5.2 La depuración casi no tiene cobertura

```text
depuracion   tareas 10   candidatas por carencia 2-5   cubren la skill 1   política AceptarPrimera
```

Con el suelo de 0,40, **una sola célula** (`qwen2.5-0.5b`, 0,467) cubre depuración. La dimensión que el
ticket 6 añadió al banco es la que menos tejido tiene.

## 6. La decisión (ticket 9)

El ADR 0026 escribió dos condiciones de reapertura:

1. **«Sin emergencia en tres versiones menores»** → se revierte. Esta es la **segunda** medición
   negativa; queda una.
2. **«O antes, si el conjunto rinde peor que la mejor célula sola»** → **esta condición se ha
   cumplido**: C 0,4157 < A 0,4267.

**Pero la lectura tiene que ser precisa, y es la única forma de no equivocarse en ninguna de las dos
direcciones:**

* Lo que rinde peor es **un órgano concreto**, la cascada conformal, calibrada sobre una señal de
  confianza que el ticket 6 del prompt 47 ya midió como mala (0,797 correctas frente a 0,642
  incorrectas).
* Lo que **no** ha fallado: el reparto por carencia (B = A, empata), los posteriores por dimensión
  (no cambiaron ninguna decisión) y la exploración (no se disparó).
* **Ninguna de las piezas que el prompt 48 añadió ha empeorado nada.** La regresión viene de una pieza
  del prompt 47 que estaba **habilitada por omisión**.

Por tanto la decisión es **desactivar la cascada por defecto** y dejar el resto en observación hasta la
tercera medición. Eso no es elegir el resultado: es quitar la única pieza que tiene daño medido.

## 7. Lo que estos números no dicen

1. **La diferencia C − A es 1,1 puntos sobre 70 tareas.** Podría ser ruido si no fuera porque el
   mecanismo está medido tarea a tarea: 5 empeoran y 1 mejora con delta −0,077. El tamaño es pequeño;
   la dirección es consistente.
2. **La exploración no se ejerció.** Sólo hay 10 tareas con política `AceptarPrimera` en la partición
   impar, y con ε ≈ 0,09 la probabilidad de cero exploraciones en 10 decisiones es alta. **No se puede
   concluir nada sobre la exploración con este experimento**, y no se concluye.
3. **ODAR no cambió ninguna decisión.** Los posteriores se actualizaron, pero con 70 tareas no se
   acumulan las observaciones suficientes para mover una estimación por encima del margen.
4. **La confianza sigue siendo `exp(media logprob)`** de modelos de 0,5 B. Es la causa raíz del daño de
   la cascada y **no se ha arreglado**: arreglarla exigiría otro motor o una calibración por tarea que
   este repositorio no tiene.
5. **El 3B no se seleccionó nunca**, así que su calidad real sobre estas 140 tareas **no se ejerció**
   en ninguna configuración. Está medido en el volcado como una célula más, pero no participa.

## 8. Estado

**Cerrado en negativo, con la causa medida y sin inventar nada.** Es la primera de las dos
oportunidades que el ADR 0026 concede; la tercera medición (prompt 49) decide si se revierte la
ontología. Ver [`docs/adr/0026-bis-pluricellular-ontology-v2.md`](../adr/0026-bis-pluricellular-ontology-v2.md).
