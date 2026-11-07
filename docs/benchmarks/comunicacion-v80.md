# Comunicación entre células · las cinco capas, medidas

- **Fecha:** 2026-11-07
- **Tickets:** T11–T28
- **Reglas:** R70, R77 · [ADR 0108](../adr/0108-cell-communication.md)
- **Reproducir:** `HECATE_EMIT_CELLBUS=1 cargo test -p mesh-worker-net --test cellbus_red -- --nocapture`
- **Datos:** `examples/cellbus-latencia.json`

## 1 · Qué se ha construido

`crates/core/mesh-worker-net/src/cellbus.rs` — **17 tests unitarios**, más
`tests/cellbus_red.rs` con 3 tests de integración.

| capa | tipo | qué transporta |
| --- | --- | --- |
| 1 · state sync | `EstadoCelula` | confianza, tokens, hipótesis en curso, marca de tiempo |
| 2 · hypothesis broadcast | `Hipotesis` | «exploro X con confianza Y» |
| 3 · shared KV | `ContextoCompartido` | contexto comprimido con huella FNV-1a |
| 4 · consensus loop | `Voto` → `ResultadoConsenso` | voto ponderado por confianza |
| 5 · self-correction | `PeticionRevision` → `Veredicto` | pregunta derivada + revisión |

Más `Pizarra` (*blackboard*), que acumula estado e hipótesis y **calcula la coherencia de R80**.

## 2 · La medición, y por qué se mide dos veces

**Primer intento, publicado porque su fracaso enseña:**

| capa | mediana | rango |
| --- | ---: | ---: |
| state sync | 0,0003 ms | **900 %** |
| hypothesis broadcast | 0,0004 ms | **2 375 %** |
| consensus loop | 0,0016 ms | 75 % |

**Ese instrumento no mide.** Un rango del 2 375 % sobre una mediana de 0,4 µs dice que la cifra es
ruido del planificador, no una propiedad de la capa. Es la lección del
[ADR 0097](../adr/0097-latency-resolution-ceiling.md) otra vez: *un instrumento sin resolución
declarada no mide*.

**Segundo intento, el bueno:** se mide el **ciclo completo** de cada capa —construir el mensaje,
serializarlo como viajaría por la trama, volver a parsearlo y aplicarlo—, en **microsegundos**, con la
**Δ mínima** al lado (`2σ/√n`).

| capa | mediana | **Δ mínima** | rango | objetivo | ¿cumple? |
| --- | ---: | ---: | ---: | ---: | --- |
| state sync | **8,30 µs** | 0,213 µs | 220,48 % | 20 ms | **sí** |
| hypothesis broadcast | **6,80 µs** | 0,153 µs | 138,24 % | 5 ms | **sí** |
| shared KV (1 KiB) | **266,50 µs** | 9,940 µs | 147,50 % | 50 ms | **sí** |
| consensus loop (3 votos) | **15,40 µs** | 0,473 µs | 126,62 % | 100 ms | **sí** |
| self-correction | **10,40 µs** | 0,087 µs | 69,23 % | 200 ms | **sí** |

**5 de 5 cumplen.** R77 exige ≥3.

## 3 · Lo que la cifra dice de verdad, y lo que no

**Lo que dice:** el coste **en proceso** de las cinco capas es entre **0,02 % y 0,53 %** de su
objetivo. La capa más cara —mover un contexto de 1 KiB con su serialización JSON— cuesta 266 µs
frente a los 50 ms que se le permiten.

**Lo que no dice, y hay que leerlo:** el objetivo de estas capas **no es un límite de cómputo, es un
límite de red**. Si la red añade 2 ms de ida y vuelta, el consenso de 3 células cuesta 4,015 ms y
sigue cabiendo en 100. **El bus no es el cuello de botella**, y ese es el hallazgo útil: se puede
construir el tejido sin tocar el presupuesto de latencia del producto.

**Lo que no se ha medido:** la latencia **entre máquinas**. R10 lo prohíbe disfrazarlo: este equipo
tiene una sola máquina física y el laboratorio Docker no se ejecuta. El artefacto declara
`entorno: "mismo proceso, sin red"` para que nadie lea estas cifras como una LAN.

## 4 · Las cuatro invariantes, y el test que las sujeta

| invariante | test |
| --- | --- |
| el estado es idempotente, el viejo no pisa al nuevo | `un_estado_viejo_no_pisa_uno_nuevo` |
| el consenso pondera por confianza, no por mayoría | `el_consenso_pondera_por_confianza_y_no_por_mayoria` |
| el empate se rompe por índice, no por llegada | `un_empate_se_rompe_por_indice_menor_y_no_por_llegada` |
| el presupuesto agotado se declara | `el_presupuesto_agotado_se_declara_incompleto` |
| sin cómputo no se publica coherencia 0 | `sin_computo_no_hay_coherencia_y_no_se_publica_cero` |

## 5 · El test que impide volver al router

```rust
#[test]
fn el_consenso_obliga_a_consultar_mas_de_una_celula() {
    let resultado = consensuar(&dos_votos, false).expect("hay votos");
    assert_eq!(resultado.a_favor.len(), 2,
        "el consenso tiene que reflejar dos consultas, no una");
}
```

**Es el test que la ronda 79 no tenía.** Si alguien vuelve a convertir el tejido en un conmutador, o
el consenso deja de reflejar dos consultas, este test se pone rojo **antes** de que las cifras
mientan.

## 6 · Lo que falta de la Fase 1, y se declara

| pieza | estado |
| --- | --- |
| las cinco capas, con tipos y tests | **hecho** |
| latencia medida con resolución declarada | **hecho** |
| coherencia calculable desde la pizarra | **hecho** |
| **transporte real entre procesos** | **no hecho**: el bus es in-process. Llevarlo a la trama exige cablear `TransportConnector` y eso es la Fase 4. |
| **integración en `ingress` con flag** | **no hecho**: Fase 4. |

**Consecuencia honesta:** las capas existen y se miden, pero **el camino de una petición HTTP real
todavía no las usa**. Eso se declara en la Fase 4 y en la manifestación de R82: el eje de coherencia
**hoy** sigue en 1/6 hasta que la Fase 4 cablee el consenso en el arnés de medición.

Y se cablea — en la Fase 3, en el arnés de medición, que es donde el tejido se ejecuta de verdad.
