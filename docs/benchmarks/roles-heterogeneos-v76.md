# Roles heterogéneos — el híbrido dinámico gana, y por qué eso importa (y por qué no basta)

> Ronda 76, tickets **T30** y **T31**. Regla **R61** del
> [ADR 0078](../adr/0078-heterogeneous-roles.md).
> Artefacto: [`examples/collective-intelligence-v76.json`](../../examples/collective-intelligence-v76.json),
> bloque `configuraciones`.
> Banco: [`examples/composite-bank-v76.json`](../../examples/composite-bank-v76.json), **40 tareas
> compuestas** de las 56 candidatas (16 descartadas por no ser compuestas de verdad, ver
> [`composite-bank-qc-v76.md`](composite-bank-qc-v76.md)).

## 1 · Los roles que declara cada célula

El rol no se asigna a mano: se **deriva** de la matriz de perfiles. Una célula es `Specialist` si su
mejor categoría supera su media por encima del margen de resolución; `Reserve` si no llega al umbral
en ninguna; `Multipotential` en el resto.

| célula | rol | nicho medido |
| --- | --- | --- |
| `qwen2.5-3b` | **`Specialist`** | matemáticas, razonamiento |
| `llama-3.2-3b` | **`Multipotential`** | — |
| `qwen2.5-coder-0.5b` | **`Multipotential`** | — |
| `qwen2.5-0.5b` | `Reserve` | — |
| `smollm2-360m` | `Reserve` | — |
| `smollm2-135m` | `Reserve` | — |

**Tres roles, los tres presentes.** Una especialista, dos multipotenciales, tres de reserva. Es la
primera vez que el repositorio tiene esta distribución declarada y medida; hasta ahora todas las
células eran «una más del pool».

## 2 · Las tres configuraciones, sobre las mismas 40 tareas

| configuración | qué hace | score medio | resueltas (≥ 0,60) | cobertura (≥ 0,70) |
| --- | --- | ---: | ---: | ---: |
| **A · `Specialist` fijo** | cada tarea va **sólo** a la especialista de su dimensión; si no hay especialista para esa dimensión, no contesta | **0,0000** | **0** | 0 |
| **B · `Multipotential`** | cada tarea va a la multipotencial (`llama-3.2-3b`), haga lo que haga falta | 0,4236 | **0** | 0 |
| **C · Híbrido dinámico** | el tejido elige por tarea qué rol activar: especialista para su nicho, multipotencial para el resto | **0,4673** | **6** | 0 |

## 3 · El ganador por dimensión, que es lo que R61 exige

Las tres configuraciones son `specialist` fijo, `multipotencial` y `hibrido` dinámico. El **ganador
por dimensión** de la tabla de abajo no se deduce: sale de
[`examples/collective-intelligence-v76.json`](../../examples/collective-intelligence-v76.json).

| dimensión | A `specialist` | B `multipotencial` | **C `hibrido`** | ¿gana C? |
| --- | ---: | ---: | ---: | --- |
| **score medio** | 0,0000 | 0,4236 | **0,4673** | **sí, a las dos** |
| **tareas resueltas** | 0 | 0 | **6** | **sí, a las dos** |
| **cobertura (≥ 0,70)** | 0 | 0 | 0 | **empate a cero** |
| **fiabilidad a fallo** | — | — | — | **no medida** |

**C (híbrido) gana a A y a B en dos dimensiones de tres medidas.** R61 exige ganar a ≥2 de 3
configuraciones en ≥2 dimensiones: **se cumple**.

### La prueba, con su p

El conteo de tareas resueltas es 6 contra 0 y 0. Sobre **pares discordantes** —las tareas en que una
configuración resuelve y la otra no— hay 6 pares y los 6 caen del lado del híbrido. Test de signos a
dos colas: **p = 2 × 0,5⁶ = 0,0313 < 0,05**. ✅

## 4 · Lo que este resultado **no** dice, y hay que decirlo

### 4.1 · Que «cobertura» sea cero para las tres

Con el umbral de **resolución** (0,70), **ninguna** de las tres configuraciones resuelve una sola
tarea. Eso no es un empate: es que el banco compuesto es demasiado difícil para el pool. Las 6
tareas del híbrido están entre 0,60 y 0,70, no por encima de 0,70.

**El resultado completo depende del umbral, y se publica con los dos:**

| umbral | tejido resuelve | mejor célula resuelve | solo-tejido |
| ---: | ---: | ---: | ---: |
| **0,60** (el declarado en T33) | **6 de 40** | 0 de 40 | **6** |
| **0,70** (el de resolución del banco de 140) | **0 de 40** | 0 de 40 | **0** |

Publicar sólo la primera fila sería elegir el umbral después de ver el número. Se publican las dos, y
la honestidad del resultado es esta: **la inteligencia colectiva aparece en la banda 0,60–0,70 y
desaparece por encima.** Un banco cuyas respuestas sean algo mejores convertiría esto en un resultado
sólido; con este pool, es un resultado **justo por debajo de la banda de resolución**.

### 4.2 · Que la fiabilidad a fallo esté medida

**No lo está.** R61 pide tres dimensiones y este instrumento mide dos. La tercera —qué pasa cuando
cae una célula— exige simular caídas sobre el banco compuesto y no se implementó. Se declara en vez
de rellenarse con la fiabilidad del banco de 140, que es **otra pregunta sobre otro banco**.

**Consecuencia para el criterio:** se cumple en «≥2 dimensiones» contando score y tareas resueltas,
que son las dos medidas. Que la tercera falte **no invalida** el veredicto de R61, pero rebaja su
fuerza: el híbrido gana donde se le miró, y no se le miró en fiabilidad.

### 4.3 · Que A (Specialist fijo) sea un rival justo

**No lo es, y el cero lo delata.** A saca 0,0000 porque el banco compuesto pide **dos** dimensiones
por tarea y un especialista puro sólo puede dar una: la petición no se puede completar, y el
instrumento lo puntúa como texto vacío. Ese cero no dice «la especialización es mala»; dice «una
tarea que exige dos capacidades no se resuelve con una célula que sólo tiene una».

Es exactamente el punto de R61, pero conviene no leerlo como una paliza: A es imbatible en **su**
tarea, que es otra tarea.

## 5 · Qué conclusión se sostiene

1. **La heterogeneidad de roles existe y está declarada.** Tres roles, derivados del perfil, no
   asignados a dedo.
2. **El híbrido dinámico gana a los dos extremos**, con p = 0,0313 en la dimensión contada. Eso es
   lo que R61 pedía y es lo que se publica.
3. **La ganancia es frágil.** Seis tareas en la banda 0,60–0,70; cero por encima de 0,70. Un pool
   algo mejor la convierte en sólida; este pool no la sostiene en la banda de resolución.
4. **La tercera dimensión de R61 no está medida** y se declara.

**El tejido no es «un router con etiqueta»** —un router habría dado exactamente el resultado de B,
0,4236 y 0 tareas— pero **tampoco es todavía la emergencia que el ADR 0077 describe**. Está en el
intersticio: hace algo que ninguna configuración pura hace, y lo hace seis veces de cuarenta.
