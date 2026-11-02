# La tesis, medida · `v3.9.0-rc2`

> **Veredicto: FALSADA.**
> El organismo **no** supera a su mejor célula. La política que corre en producción **es** la
> constante, y la única política que sí discrimina por tarea pierde 6,4 puntos de score pagando un
> 32 % más de tokens.
>
> No es un fracaso del proyecto: es la primera vez que la frase central se mide entera, con coste
> incluido, en un solo número y con un test que falla si la medición deja de comparar algo.

---

## 1. La pregunta, escrita antes de mirar los números

El proyecto existe para sostener una afirmación:

> **el organismo supera a su mejor célula**

Se había medido por partes —`metrica_23` la especialización, `metrica_26` el margen del oráculo,
`metrica_8` la política por confianza, `metrica_24` la activación del juez— y ninguna de esas cifras
responde a la pregunta. Todas comparan **algo**; ninguna compara lo que el organismo entrega contra
lo que entrega la constante **al mismo coste**.

Una victoria en score pagada con el doble de tokens y el triple de latencia no es un organismo
mejor: es un modelo más caro. Por eso la condición se escribe entera, y con las tres a la vez:

```text
score(organismo)  >  score(constante)
tokens(organismo) <=  tokens(constante)
p50(organismo)    <=  p50(constante)
```

## 2. El instrumento

`crates/core/hecate-node/tests/four_metrics.rs::metrica_27_tesis`.

| pieza | valor |
| --- | --- |
| respuestas | `examples/emergence-raw-v2.json`, 840 filas reales de `llama-server` |
| tareas | 140 |
| células | 6 |
| juez | `EmbeddingJudge` (`matriz_juez_nuevo`) |
| llamadas a un modelo durante el test | **0** |

Cero llamadas importa: la cifra describe lo que esos modelos contestaron, no lo que contestarían
hoy. Es la misma regla que el resto de `four_metrics.rs`, y por eso es comparable con todo lo demás.

## 3. La tabla

```
politica                             score   tokens   p50_ms   p95_ms   D_const    D_orac   desv
constante                           0.5645     11.8   2859.1  12296.4   +0.0000   -0.0509      0
odar (mu-1sigma, ciego a la tarea)  0.5645     11.8   2859.1  12296.4   +0.0000   -0.0509      0
organismo (utility_matching)        0.5282     15.5   2602.8  10458.9   -0.0363   -0.0872     60
oraculo                             0.6154     16.5   2140.8  13270.8   +0.0509   +0.0000     75
```

- **`D_const`** — diferencia de score contra la constante.
- **`D_orac`** — diferencia de score contra el oráculo.
- **`desv`** — en cuántas de las 140 tareas la política eligió una célula distinta de la constante.

## 4. Los tres hallazgos, en orden de gravedad

### 4.1 ODAR **es** la constante

```
ODAR elige qwen2.5-3b en las 140 tareas (0 desvios de la constante)
```

`calidad_ajustada_de` ordena los peers por `mu - lambda·sigma` con `lambda = LAMBDA_INCERTIDUMBRE = 1,0`. Esa
ordenación **no depende de la tarea**: un peer no tiene «una calidad para esta tarea», tiene una
calidad. Así que ODAR elige el mismo peer para las 140 y su score es idéntico al de la constante
hasta el último decimal.

Esto ya estaba escrito en `docs/benchmarks/odar-ts-v39.md` y en el hallazgo del prompt 65 —`ODAR` =
`mu - lambdasigma`, no un algoritmo de bandidos—, pero no se había **medido el efecto sobre la tesis**. Ahora
sí:

> La política de producción no es una política de enrutado. Es una constante que se llama distinto.

Ninguna cantidad de calibración la va a hacer ganar, porque no hay nada que calibrar: su decisión no
tiene señal por tarea.

### 4.2 La única política que discrimina pierde, y encima cuesta más

`utility_matching` sí elige por tarea —60 desvíos— y aun así:

- **score 0,5282 contra 0,5645** -> pierde **6,4 %**;
- **tokens 15,5 contra 11,8** -> paga **un 32 % más**.

El perfil de la tarea no identifica a la célula que rinde. Elegir «la célula cuyo perfil se parece a
los requisitos de la tarea» no es lo mismo que elegir «la célula que acierta esta tarea», y la
diferencia entre esas dos frases es exactamente lo que la tabla mide.

Su `p50` **sí** baja (2602,8 contra 2859,1), pero eso no compensa: la condición exige score mayor, y
el score baja.

### 4.3 El margen existe, pero está fuera del alcance del enrutado

`oráculo - constante = +0,0509`.

No es un tejido sin diversidad: elegir bien vale medio punto de cada diez. El oráculo reparte así:

| célula | tareas en que gana |
| --- | --- |
| `qwen2.5-3b` | 66 |
| `llama-3.2-3b` | 26 |
| `qwen2.5-coder-0.5b` | 19 |
| `qwen2.5-0.5b` | 14 |
| `smollm2-360m` | 10 |
| `smollm2-135m` | 5 |

**Las cinco células que no son la constante ganan 74 de 140 tareas.** El margen es real y es grande.
Lo que no existe es un mecanismo que lo capture sin conocer la respuesta.

## 5. Qué se falsó, y qué no

Esto importa más que el veredicto.

| afirmación | estado |
| --- | --- |
| «enrutar por perfil de tarea con células estáticas gana a la constante» | **falsada** con 140 tareas y un juez |
| «la política de producción discrimina por tarea» | **falsada**: 0 desvíos en 140 tareas |
| «el tejido no tiene diversidad» | **falsa**: el oráculo gana `+0,0509` |
| «toda política de enrutado posible es inútil» | **no medida** — y no se puede afirmar |
| «el organismo nunca podrá superar a su célula» | **no medida** |

La última fila es la que se suele saltar. Lo falsado es **una familia de políticas**: las que ordenan
por una señal disponible *antes* de ver la respuesta. Que el margen esté ahí y no se alcance dice que
la señal que falta no es más calibración —es información sobre el acierto— y que ninguna reordenación
de lo que ya se sabe lo va a producir.

RouterBench (`2403.12031`) llega al mismo sitio por otro camino: los routers entrenados baten a la
constante en sus benchmarks, pero el margen se estrecha mucho cuando se controla el coste, y varios
routers publicados pierden contra un baseline trivial al normalizar el presupuesto.

## 6. Qué haría falta para que saliera CONFIRMADA

No es una lista de deseos: es la condición de reapertura, y se puede comprobar.

1. **Una señal por tarea que exista antes de la respuesta.** El perfil de requisitos no lo es —mide
   parecido, no acierto—. Candidatas con literatura detrás, ninguna medida aquí: dificultad estimada
   por perplejidad de la NCM (`docs/benchmarks/ncm-entropy-v39.md`), o confianza del propio modelo.
2. **Un tejido donde la constante no sea también el techo del oráculo.** Hoy `qwen2.5-3b` gana 66 de
   140 y su media es la más alta; el margen aparece justo en las 74 donde pierde. Con una célula
   dominante tan clara, cualquier router tiene que acertar mucho para no perder.
3. **Coste medido como restricción y no como resultado.** Aquí ya se mide; lo que falta es una
   política que lo respete *y* gane.

Si (1) no aparece, la línea de enrutado se cierra y el proyecto se queda con lo que sí funciona: el
juez activo (**+0,1068 puntos, -51,3 % de tokens**), la NCM (**2,717 bits/byte** frente a 3,493 de
bz2, sobre los 16 documentos de `examples/ncm-test-manifest.txt`) y la cascada conformal.

## 7. Lo que el test exige, y por qué eso lo hace honesto

Un test que solo imprime no es un test. Éste afirma tres cosas que **sí** pueden fallar:

```rust
assert!(oraculo.score >= politica_constante.score);
assert!(organismo.desvios > 0);
assert_eq!(odar.desvios, 0);
assert_eq!(odar.score, politica_constante.score);
```

- La primera es definicional, y por eso vale: si el oráculo puntúa por debajo de la constante, la
  matriz de puntuaciones o el cargador están mal, no la tesis.
- La segunda impide el verde vacío. Una política que elige siempre la constante daría un score
  idéntico y una comparación que no compara nada — exactamente el fallo que la regla 1 prohíbe.
- Las dos últimas fijan el hallazgo 4.1 como invariante. El día que alguien le dé señal por tarea a
  ODAR, `desvios` dejará de ser 0 y el test lo dirá antes de que la documentación se quede atrás.

## 8. Consecuencias

Según el prompt 66, hay tres desenlaces y los tres son progreso. Éste es el tercero:

| desenlace | versión | acción |
| --- | --- | --- |
| confirmada | `v3.9.0` | cerrar la línea como ganada |
| no confirmada | `v3.9.0-rc2` | seguir midiendo |
| **falsada** | **`v3.9.0-rc2`** | **cerrar la línea de enrutado con esta medición** |

La versión es `v3.9.0-rc2`. El porcentaje real baja, y se publica la bajada (regla 11): la fase 3
—enrutado y organismo— pasa del 23,8 % de peso cumplido que figuraba a lo que esta medición sostiene,
y `docs/operations/real-progress.md` lleva la cuenta fila por fila.

---

## Reproducir

```bash
CARGO_TARGET_DIR=... cargo test -p hecate_node --test four_metrics metrica_27_tesis -- --nocapture
```

Salida esperada: la tabla de §3 y `VEREDICTO: FALSADA`. Si el veredicto cambia sin que cambie la
tabla, el bug está en el veredicto; si cambia la tabla sin que cambie el código, alguien regeneró
`examples/emergence-raw-v2.json` y hay que volver a leer esto entero.
