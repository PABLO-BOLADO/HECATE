# ADR 0108 · R77 · La comunicación entre células es la pieza central

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R77 · refuerza R7 (el organismo es el producto) y R62 (doble naturaleza)

## 1 · El hecho que obliga

`grep -rln 'hypothesis\|blackboard\|consensus\|state_sync' crates/core/*/src/*.rs` devuelve **cero
ficheros**. El «tejido» que el proyecto publica es, en el código, un **conmutador**: `ingress.rs` elige
un par con `calidad_ajustada_de` y le reenvía la petición entera. No hay segunda consulta, no hay
comparación, no hay revisión.

**Sin comunicación no hay tejido: hay un *job queue*.** Y un *job queue* no puede superar a su mejor
destino, porque nunca usa dos a la vez.

## 2 · La decisión: cinco capas, con latencia objetivo

| # | capa | qué transporta | objetivo | por qué ese número |
| ---: | --- | --- | ---: | --- |
| 1 | **state sync** | estado vivo de cada célula: confianza, hipótesis en curso, tokens gastados | **<20 ms** | por debajo del *tick* de un router; permite reaccionar dentro de la petición |
| 2 | **hypothesis broadcast** | «exploro X con confianza Y» a la pizarra | **<5 ms** | es un mensaje de 40 bytes; si cuesta más que eso, el mensaje está mal diseñado |
| 3 | **shared KV** | contexto ya precalculado, comprimido | **<50 ms** | el prefill medido es de ~178 ms; ahorrar la mitad justifica 50 |
| 4 | **consensus loop** | votos ponderados + re-evaluación tras ver los demás | **<100 ms** | una ida y vuelta en loopback son 8 ms; 100 deja margen para 3 células |
| 5 | **self-correction** | petición de revisión de una célula a otra | **<200 ms** | incluye una generación corta del revisor |

**Las cinco se implementan en `crates/core/mesh-worker-net/src/cellbus.rs`.** No se añade transporte:
el bus usa el `TransportConnector` que ya existe y añade **tipos de mensaje**, para que funcione igual
por TCP, UDP, QUIC, WiFi, Bluetooth o móvil.

## 3 · El protocolo, en tipos

```rust
pub enum MensajeBus {
    Estado(EstadoCelula),        // capa 1
    Hipotesis(Hipotesis),        // capa 2
    Contexto(ContextoCompartido),// capa 3
    Voto(Voto),                  // capa 4
    Revision(PeticionRevision),  // capa 5
}
```

Cuatro invariantes que el código hace cumplir:

1. **El estado es idempotente y lleva marca de tiempo.** Perder una actualización no pierde
   información: la siguiente la sustituye. Por eso el estado puede ir por un camino sin confirmación
   y el voto no.
2. **El consenso es ponderado por confianza, no por mayoría simple.** Con 6 células donde una es
   mucho mejor, la mayoría simple la ahogaría. Es la lección de *LLM-Blender* (arXiv:2306.02561).
3. **La revisión se pide con una pregunta derivada, no con «revísalo».** *Chain-of-Verification*
   (arXiv:2309.11495) demuestra que una pregunta concreta reduce alucinación; una instrucción vaga no.
4. **Ninguna capa bloquea la respuesta más allá de su objetivo.** Si el presupuesto se agota, se
   responde con lo que haya y **se declara `consenso_incompleto: true`**. Un tejido que se cuelga por
   esperar al consenso es peor que un router.

## 4 · Lo que este ADR prohíbe

- **Prohibido llamar «tejido» a un camino que consulta una sola célula.** Si
  `células_consultadas == 1`, el artefacto de medición lo declara y la coherencia lo delata (R80).
- **Prohibido medir la inteligencia colectiva sin el bus activo.** La medición sin bus mide el techo
  del router, que ya se midió en la ronda 79 y dio `artefacto`.
- **Prohibido inventar la latencia.** Cada capa publica su mediana **y su rango**; una capa que no se
  puede medir se declara `no medida`, no se estima.

## 5 · Lo que este ADR **no** promete

No promete que las cinco capas estén en el camino de una petición HTTP real este mismo día. Promete
que **existen, tienen test y tienen latencia medida**, y que la medición holística las usa. Llevarlas
al `ingress` con un flag es trabajo de la Fase 4 y se mide aparte.

## Verificación

| qué | cómo |
| --- | --- |
| las 5 capas existen | `cargo test -p mesh_worker_net cellbus` |
| la latencia está medida | `docs/benchmarks/comunicacion-v80.md` con mediana y rango por capa |
| ≥3 de 5 cumplen su objetivo | `python scripts/check-rules.py --solo-comunicacion` |
| la medición holística las usa | `python scripts/measure-holistic-intelligence.py` escribe `celulas_consultadas` |
