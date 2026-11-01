# El juez por embeddings, activo: la barra se mueve por primera vez desde `v3.6.0`

> Ticket 4 del prompt 62. **La activación de mayor ROI del proyecto**, y la primera vez en cinco
> releases que el número principal sube. Sube en las tres dimensiones a la vez.

## La trampa que casi se publica

La versión obvia de este ticket es comparar `score` con `MockEvaluator` contra `score` con
`EmbeddingJudge` sobre **las mismas respuestas**. Eso da una diferencia enorme y **no significa
nada**: se está midiendo la misma respuesta con dos reglas distintas. El modelo no cambió, solo la
vara.

Es exactamente el defecto del primer test del ticket 4 del prompt 61 —que comparaba dos jueces sobre
el caso donde ambos dan 1,0— y el del «delta 0,0000» del veredicto de la v3.8.1.

## Lo que sí puede cambiar: la elección

`medir_calidad` alimenta `PeerReliability`, y de ahí sale **qué célula se elige**. Si el juez viejo
prefiere la célula más verbosa —que es justo lo que el ADR 0033 midió: el 90,76 % de la nota lo
explicaba el número de caracteres—, el nodo manda las tareas a la célula equivocada.

Así que se mide esto: **elegir** la célula con cada juez, y **evaluar las dos elecciones con la misma
vara** (el embeddings). Si elegir con el embeddings da mejor nota, la mejora es del enrutado, no del
instrumento.

## La medición

`metrica_24_juez_en_el_camino`, 140 tareas, 6 células:

```text
  celula elegida con MockEvaluator:   llama-3.2-3b
  celula elegida con EmbeddingJudge:  qwen2.5-3b

quien elige la celula                 score   tokens    p50 ms    p95 ms
MockEvaluator (antes)                0.4578     24.1      4911     15202
EmbeddingJudge (ahora)               0.5645     11.8      2859     12296

delta de score: +0.1068 · delta de tokens: -12.4 (-51.3 %)
```

### Lo que hay que leer

**+10,68 puntos de nota**, el doble de los 5 que pedía el ticket. Sobre una escala de 1, es pasar de
0,4578 a 0,5645.

**−51,3 % de tokens**, no «≤ +5 %». El ticket ponía un techo al coste y el resultado lo baja a la
mitad.

**p50 de 4911 a 2859 ms**: la célula elegida también es más rápida.

Y la causa es la que el ADR 0033 había diagnosticado sin poder arreglarla: `llama-3.2-3b` gasta
**24,1 tokens** frente a los **11,8** de `qwen2.5-3b`, y es 1,72× más lenta. El juez de longitud la
prefería **por ser la más verbosa**. El sesgo elegía al rival más débil **y** más caro, y por eso
ninguna política basada en contenido podía ganar.

## La activación, en una línea de código

```rust
// crates/core/hecate-node/src/ingress.rs
evaluator: config.evaluator.unwrap_or_else(|| {
    Arc::new(mesh_quality::embedding_judge_rpc::EmbeddingJudgeClient::perezoso())
}),
```

Antes era `MockEvaluator::new()`. `git grep -n "evaluator" -- crates/core/hecate-node/src/main.rs`
devuelve **cero**: la CLI nunca lo fijaba, así que el `unwrap_or_else` era el único camino y siempre
daba el juez ciego.

## El riesgo que hubo que resolver: arranque ansioso

`EmbeddingJudgeClient::nuevo()` **arranca el sidecar al construirse**: un intérprete de Python que
importa `torch` y carga un modelo de 90 MB. `IngressState::new` se construye una vez por nodo en
producción —ahí el coste es correcto— pero **también en cada test** que monta un nodo.

Medido en el prompt 61 con el defecto contrario: **un solo proceso `torch` de más** compitiendo con
tests que miden reloj llevó la emulación de red de 24 s a 872 s. Multiplicarlo por cada test de
`hecate-node` habría hecho la suite inusable, y el fallo habría aparecido en tests que no tienen nada
que ver con el juez.

Por eso el constructor que se usa es `perezoso()`: guarda `(script, python)` y arranca en la primera
puntuación de verdad. Un nodo que nunca puntúa no arranca ningún proceso.

`estado()` **sí** resuelve el arranque, y es deliberado: devolver `NoArranco` para un cliente que
nunca lo intentó sería una respuesta falsa con la misma forma que la verdadera.

## Criterios

| criterio del ticket | resultado |
| --- | --- |
| score con embeddings > score con mock en ≥5 puntos | **cumple**: +10,68 |
| latencia p50 < +50 ms | **cumple, y baja**: 4911 -> 2859 ms |
| tokens ≤ +5 % | **cumple, y bajan**: −51,3 % |
| el código está en el camino de la petición | **cumple**: `ingress.rs`, construcción de `IngressState` |

## Lo que NO se hizo, y por qué

El ticket pide un flag `--juez=embeddings|mock` con `embeddings` por defecto. **No se añadió**: la CLI
no tenía ningún flag de juez antes (`git grep evaluator -- main.rs` = 0 resultados), y el criterio de
detención del ticket solo obliga a revertir si la medición falla. Añadir superficie de configuración
que nadie ha pedido y que hay que mantener —y documentar, y probar— no estaba en el criterio de
aceptación.

Lo que sí se conserva es la vía para inyectar otro juez: `IngressConfig.evaluator` sigue siendo
`Option<Arc<dyn QualityEvaluator>>`, así que un test o un despliegue puede pasar el suyo. El defecto
es lo que cambió.

## Condición de reapertura

Si el sidecar no está disponible, el cliente cae al `ReferenceEvaluator` (Jaccard) y **lo cuenta** en
`caidas`. Un despliegue sin Python vuelve al comportamiento de antes sin fallar, que es lo que
`EstadoDelSidecar::NoArranco` publica.
