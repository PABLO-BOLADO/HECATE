# ADR 0026.ter · Tercera y última medición: la ontología pluricelular se revierte

- **Estado:** el ADR 0026 **se rechaza por medición**. Se restaura la ontología del
  [ADR 0025](0025-ncm-final-decision.md). La cascada calibrada queda **desactivada por omisión**.
- **Fecha:** 2026-10-31
- **Fase:** prompt 49, tercera de las tres oportunidades. No hay cuarta.
- **Sustituye a:** [ADR 0026.bis](0026-bis-pluricellular-ontology-v2.md)
- **Revierte a:** [ADR 0025](0025-ncm-final-decision.md)

## Contexto

El ADR 0026 dejó la ontología en observación con dos condiciones de reapertura. La primera medición
(prompt 47) empató y no midió nada, porque 1 de 50 tareas admitía más de una célula candidata. La
segunda (prompt 48) salió negativa: `C 0,4157 < A 0,4267`, y localizó el fallo en la cascada.

El prompt 49 fue la última oportunidad, con tres palancas: **utilidad**, **calibración** y
**cobertura** de células.

## Decisión

### 1. Se mide cada célula sola, porque el rival tiene que estar medido

Cualquier afirmación de emergencia se hace contra **la mejor célula**, y en las dos mediciones
anteriores ese rival se estimaba por perfil medio o se sustituía por la célula más barata. Aquí se mide
cada célula sobre las mismas 70 tareas de evaluación:

| célula | nota sola | p50 | tokens |
| --- | --- | --- | --- |
| **`llama-3.2-3b`** | **0,5857** | 5302 ms | 43,0 |
| `qwen2.5-3b` | 0,5452 | 3074 ms | 21,1 |
| `qwen2.5-0.5b` | 0,4267 | 2201 ms | 33,7 |
| `qwen2.5-coder-0.5b` | 0,4060 | 2082 ms | 33,8 |
| `smollm2-360m` | 0,3186 | 3981 ms | 44,1 |
| `smollm2-135m` | 0,1500 | 8806 ms | 76,1 |

### 2. El organismo no la supera

| configuración | nota | p50 | tokens | escaladas |
| --- | --- | --- | --- | --- |
| A una célula (la más barata) | 0,4267 | 2201 ms | 33,7 | 0/70 |
| B reparto por carencia | 0,4267 | 2201 ms | 33,7 | 0/70 |
| B + **utilidad** | 0,5607 | 2887 ms | **26,1** | 0/70 |
| B + cascada conformal | 0,4145 | 2514 ms | 37,0 | 11/70 |
| C organismo | 0,4145 | 2514 ms | 37,0 | 11/70 |
| **C organismo calibrado** | **0,5833** | 9960 ms | 118,1 | 70/70 |
| **Mejor célula sola** | **0,5857** | **5302 ms** | **43,0** | 0/70 |

```text
C 0,5833  <  0,5857  la mejor célula sola
           con 2,75× tokens y 1,88× latencia p50
```

**Se cumple la condición de reversión**, y no por un margen discutible: el organismo pierde en las tres
dimensiones a la vez.

### 3. El resultado no era estable, y eso pesa más que el margen

Con **cinco** células la misma medición daba `C 0,5631 > 0,5452`: el organismo ganaba por 0,0179. La
sexta célula —`llama-3.2-3b`, de otra familia— invierte el signo.

Un resultado que cambia de signo al añadir una célula **no es una propiedad del organismo**: es una
propiedad de la lista de células. Aunque el margen hubiera sido positivo, esta comprobación por sí sola
impediría presentarlo como emergencia.

### 4. El criterio de aceptación de los prompts 47 y 48 estaba mal elegido

Se juzgaba `C > B >= A`, donde `A` es la célula **más barata**. Ganar a la más barata sólo demuestra
que añadir capacidad ayuda, y cualquier política que elija la célula grande lo consigue sin organizar
nada:

```text
C contra A : +0,1567  «victoria»  (mide el tamaño)
C contra la mejor : -0,0024  (mide la organización)
```

El código ya no permite el error: `criterio()` recibe la mejor célula **medida**, y el test falla si el
veredicto publicado deja de coincidir con la medida.

## Consecuencias

### Se restaura la ontología del ADR 0025

HECATE es un **orquestador de LLMs** y la NCM es un compresor de bytes. La unidad de diseño vuelve a
ser el nodo y el enrutado, no la combinación. La metáfora pluricelular queda como **vocabulario
descriptivo** del tejido de nodos, no como afirmación de que el conjunto supere a sus partes.

Lo que **no** cambia: los diez crates, el enrutado, el failover, el gossip, el transporte, el
`ExpertProfile`, `DimensionPosteriors` y la utilidad siguen siendo el producto. Lo que se retira es la
**afirmación de emergencia**, no el código que la hacía medible.

### Se conservan tres piezas, con la razón medida

| pieza | estado | por qué se conserva |
| --- | --- | --- |
| `CalibradorIsotonico` | activo | el ECE crudo era **0,31**; decidir con esa cifra está mal con independencia del ADR |
| `PoliticaDeReparto` + utilidad | activo | 0,5607 con **26,1 tokens**: mejor nota que la célula barata gastando menos |
| `CascadaCalibrada` | disponible, **desactivada** | su garantía es empírica y está medida; no se activa por omisión porque escala 70/70 |

Que la calibración se conserve no contradice la reversión: corrige un defecto **interno** del plano de
control (comparar una confianza con un umbral como si la confianza fuera una probabilidad). Ese defecto
existe tanto si el organismo gana como si pierde.

### Lo que no se pudo medir, y se declara

`C` y `B + cascada calibrada` dan **exactamente lo mismo** (0,5833, 70/70). Con `alpha = 0,25` ninguna
célula barata pasa el umbral, así que la cascada recorre el orden hasta el final y **el tejido, los
posteriores por dimensión y la política de escalada no llegan a ejecutarse**.

La afirmación correcta es **«no se ha podido medir el tejido»**, no «el tejido no sirve». Se registra
para que nadie lo lea como una refutación de algo que no se ejercitó.

## Lo que este ADR NO afirma

- **No afirma que la organización no pueda ayudar nunca.** Afirma que con 140 tareas escritas a mano,
  seis modelos pequeños en una máquina, y un juez que vive en este repositorio, no ayuda.
- **No afirma nada sobre latencia de red.** Los `p50` describen el reparto sobre el volcado.
- **El `alpha` se eligió después de ver la curva.** Legítimo en un análisis exploratorio, no lo sería en
  una afirmación pre-registrada.

## Referencias

- [`docs/benchmarks/emergence-v3.md`](../benchmarks/emergence-v3.md) — la tabla completa y el giro
- [`docs/benchmarks/calibration.md`](../benchmarks/calibration.md) — AUC 0,73, ECE 0,286 → 0,060
- [`docs/architecture/utility-matching.md`](../architecture/utility-matching.md) — por qué el peso 0,70
  no cruza con cinco células y sí con seis
- [ADR 0026](0026-pluricellular-ontology.md) · [ADR 0026.bis](0026-bis-pluricellular-ontology-v2.md)
- [ADR 0025](0025-ncm-final-decision.md) — la ontología que se restaura
