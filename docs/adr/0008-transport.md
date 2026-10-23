# ADR 0008 · Transporte: la política de QUIC se implementa; QUIC no

- **Estado:** aceptado, **con una parte bloqueada**
- **Fecha:** 2026-10-23
- **Fase:** 6 del roadmap (`v0.14.0`)

## Contexto

QUIC mejora al TCP en un caso concreto: **una pérdida no bloquea los demás flujos**, porque cada
flujo es independiente dentro de la misma conexión UDP. En un pipeline, un paquete perdido de una
etapa no congela las otras.

La fase pedía implementar QUIC y demostrar una mejora del 20 % en el p95.

## Decisión

**Se implementa la política y se declara el bloqueo. No se simula QUIC.**

### Por qué no se implementa QUIC

Rust no trae QUIC en la biblioteca estándar. Hace falta `quinn` o `s2n-quic`, con su pila de TLS
(`rustls`, `ring`/`aws-lc`, certificados, verificación). Son ~30 cajas transitivas y una superficie
criptográfica más que mantener, en un proyecto que hasta hoy no tiene ninguna dependencia fuera de
`tokio`, `tonic` y `serde`.

Eso es una **decisión de arquitectura de dependencias**, no un detalle de implementación, y no se
toma dentro de una fase de roadmap. Introducir 30 cajas sin poder auditarlas para poder escribir
«QUIC medido» sería cambiar un número del informe por un riesgo real del proyecto.

### Qué sí se implementa

`mesh-worker-net::transport_quic` contiene lo que no depende de la pila:

| Elemento | Qué resuelve |
| --- | --- |
| `Transport` | enumera TCP, QUIC y QUIC+FEC, y `is_available()` distingue **recomendar** de **poder** |
| `recommend(rtt, jitter, loss)` | la política, con umbrales con nombre y motivo escrito |
| `QuicConfig` | los parámetros que un motor QUIC necesitaría, para que la decisión quede escrita |

`TransportRecommendation::is_optimal()` devuelve `false` cuando la política pide QUIC y sólo hay
TCP. Es la pieza que impide que el sistema se crea mejor de lo que es.

### La política

| Red medida | Transporte | Motivo |
| --- | --- | --- |
| pérdida < 0,1 % y jitter < 5 ms | TCP | el bloqueo entre flujos no se manifiesta |
| pérdida ≥ 0,1 % o jitter ≥ 5 ms | QUIC | los flujos independientes evitan el bloqueo |
| pérdida ≥ 5 % | QUIC + FEC | a partir de ahí conviene redundancia explícita |

Son **política**, no medición. Están en constantes con nombre para poder discutirlas y cambiarlas
con otro ADR.

### Compresión de la caché KV

`python/hecate/kv/cachegen.py` empaqueta cada bloque con el ancho de bits que su contenido permite,
**atado a una condición de precisión**: nunca un paso más grueso que `pico_global / 127`.

La primera versión recortaba bits después de cuantizar y los tests la destaparon: un 127 guardado en
4 bits se relee como `-1`. Los valores salían con el signo cambiado. La condición de precisión es lo
que hace que eso no pueda pasar.

**No se implementa el codificador aritmético de *CacheGen*.** Exige un modelo entrenado con pesos
que este repositorio no tiene.

## Consecuencias

**Buenas.**

- La política de transporte está tomada y probada; cuando la pila QUIC esté disponible, sólo hay
  que conectar el motor: la decisión ya está escrita.
- El sistema **dice** cuándo no está sirviendo con el transporte óptimo, en vez de asumirlo.
- La compresión de KV es medible y su precisión está acotada por construcción.

**Malas.**

- **El criterio de la fase no se cumple completo.** Mejorar el p95 un 20 % con QUIC exige QUIC. No
  se ha medido, y no se va a presentar una predicción como medición.
- Sin QUIC, el bloqueo entre flujos sigue ahí en redes con pérdida. En loopback —el único entorno
  disponible— no se manifiesta, lo que hace que el problema sea invisible en desarrollo y real en
  producción.

## Verificación

- `transport_quic.rs` — 6 tests: loopback limpio se queda en TCP, pérdida empuja a QUIC, pérdida
  alta pide FEC, jitter solo justifica QUIC, y `is_available` distingue recomendar de poder.
- `tests/python/test_kv_cachegen.py` — 9 tests: tamaño medido sobre el búfer, error acotado,
  anchos por contenido, casos límite.

## Lo que falta para cerrar la fase

1. Decidir en un ADR si se acepta `quinn` (o `s2n-quic`) como dependencia.
2. Conectar `Transport` a un motor real y medir p50/p95 con pérdida inyectada.
3. Comparar contra TCP con el mismo perfil de red.

Pasos 2 y 3 no requieren diseño nuevo: la política ya está.
