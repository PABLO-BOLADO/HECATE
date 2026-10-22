# JEV como plano de decisión (System One)

> **Aviso de verificación.** El contrato HTTP que implementa `crates/mesh-orchestrator/src/jev.rs`
> (`POST /v1/systemone` con `{questions, state}` → `{choice, score, noul}`) es el que
> describe el informe de investigación del proyecto **[citado]**. **No he podido
> contrastarlo contra el servicio real**, así que el adaptador está aislado en dos
> funciones —`build_request` y `parse_decision`— para que un cambio de esquema no toque
> transporte, tiempos de espera ni degradación. Todo lo demás del módulo está probado
> contra un servidor HTTP local **[medido aquí]**.

## 1. Qué es y qué no es

JEV es un modelo de decisión estructurada: recibe un estado y devuelve **una elección**
entre opciones enumeradas, con una puntuación de confianza y una justificación corta
(`noul`). Latencia declarada: **70–500 ms** por llamada, mediana de **92 ms** en
despliegues optimizados **[citado]**.

Lo que **no** es:

* No escribe prosa. No se le pide texto libre, ni razonamiento largo, ni generación de
  contenido.
* No sustituye al pipeline NCM. Decide *qué* pipeline atiende; no atiende.

Esa distinción es la que lo hace útil aquí. Un generador de texto de 92 ms sería
inútilmente caro para enrutar. Un decisor de 92 ms que acierta la ruta es barato comparado
con la inferencia de 40–60 ms/token que ahorra mal encaminada.

## 2. System 1 / System 2

```text
petición
   │
   ├─► JEV  (System 1: rápido, barato, decide)      ~92 ms
   │        │
   │        ├─ confianza alta → pipeline elegido
   │        └─ confianza baja / sin respuesta → router determinista
   │
   └─► pipeline NCM (System 2: lento, caro, genera) 40–60 ms/token
```

El paralelismo con los dos sistemas de Kahneman no es decorativo: describe un compromiso
real. El sistema rápido puede equivocarse; el diseño lo asume y pone un suelo determinista
debajo.

**La escalada por confianza no está implementada.** `RouteDecision` transporta `score`, así
que el dato existe y el llamante puede usarlo, pero no hay una política automática de
"si `score < 0.6`, escala a un pipeline mayor". Es una decisión de producto, no técnica, y
quien la implemente debe decidir el umbral con medidas.

## 3. Las dos decisiones

### Enrutamiento

```rust
let client = JevClient::new(JevConfig::default());     // endpoint + timeout 500 ms
let candidates = candidates_for(&state, "ncm-base");   // sólo pipelines vivos
let decision = client.decide_route(&state, &candidates).await?;
// decision.pipeline_id, decision.source, decision.score, decision.elapsed_ms, decision.degraded
```

El estado que viaja incluye el modelo, los nodos caídos, el número de nodos vivos y, por
candidata, su latencia estimada. Las candidatas se filtran **antes** de preguntar: nunca se
ofrece a JEV un pipeline con un nodo caído, porque elegirlo obligaría a rechazar su
respuesta y preguntar otra vez.

### Crecimiento

```rust
let action = client.decide_growth(&state, &nuevo_nodo).await?;   // Replicate | ExtendDepth | AddExpert
```

Si JEV calla, el *fallback* **no es una invención**: es la cascada FSENNL de
`growth_decision`, la misma que documenta `docs/growth-protocol.md`. Un test verifica que
la acción degradada es idéntica a la de la cascada **[medido aquí]**.

## 4. Degradación: cuatro reglas

| Situación | Comportamiento | Test |
| --- | --- | --- |
| JEV no responde en 500 ms | *fallback* determinista, `degraded` con el motivo | ✅ timeout respetado (< 350 ms) |
| JEV devuelve un código ≠ 200 | *fallback*, `degraded` | ✅ |
| JEV elige una opción que no estaba en las candidatas | se **descarta** y se degrada | ✅ |
| No hay candidatas vivas | `NoCandidates` (único error duro) | ✅ |

La tercera regla es la más importante y la menos obvia. Aceptar una elección fuera del
conjunto de opciones parece "confiar en el modelo", pero significa ejecutar un plan que no
existe. Un decisor que alucina la opción se descarta; no se le obedece.

Y por eso el *fallback* **no es un error**: es un camino de primera clase. `RouteDecision`
lleva `source: Jev | Fallback` y `degraded: Option<String>` porque saber *quién* decidió es
tan importante como la decisión. Un plano de decisión que puede tumbar el clúster cuando se
cae no es un plano de decisión, es un punto único de fallo.

## 5. El coste se redondea a cero, pero no es cero

El argumento es que 92 ms de decisión son despreciables frente a la inferencia. Es cierto
**por petición individual** y falso **bajo carga**: a 100 peticiones/s, 92 ms de decisión
por petición son 9.2 s de trabajo de decisión por segundo — más de nueve núcleos dedicados
sólo a decidir, o una cola que crece.

De ahí que `decide_route` sea **opcional por diseño** (`JevConfig::disabled()` decide con el
router determinista sin coste de red) y que el *timeout* sea de 500 ms y no de 5 s. Para
carga alta, el router determinista —que cuesta microsegundos— es la opción correcta, y el
código permite elegirla sin cambiar nada más.

## 6. Qué falta

* **Escalada System 1 → System 2 por confianza.** El dato (`score`) existe; la política no.
* **Caché de decisiones.** Dos estados idénticos producen dos llamadas. Un caché con
  invalidación por cambio de membresía ahorraría la mayor parte del coste bajo carga.
* **Contraste con el servicio real.** El contrato está implementado según el informe; no
  verificado contra un despliegue. Si difiere, `build_request` y `parse_decision` son las
  dos únicas funciones a tocar.
* **Comparativa de precisión de ruta.** No hay medidas de "cuántas veces acierta JEV frente
  al router determinista". Sin eso, la ventaja es plausible pero no demostrada.
