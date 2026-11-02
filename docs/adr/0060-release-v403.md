# ADR 0060 · Se emite `v4.0.3`, no `v4.1.0`

- **Fecha:** 2026-11-02
- **Estado:** Aceptado
- **Relacionado:** [0059](0059-capacity-metric.md), [0058](0058-release-v402.md)

## Contexto

El prompt 72 pide `v4.1.0` y define su visión a corto plazo así: «la métrica sube por primera vez desde
`v3.9.0-rc1`, el motor tiene tests de integración multi-transporte, y el Jetson Orin está formateado y
midiendo como nodo secundario».

De esos tres, uno se cumple y dos no:

| condición de `v4.1.0` | estado |
| --- | --- |
| la métrica sube por primera vez | **sí**, de 36,56 a 62,57 — pero ver abajo |
| el motor con tests multi-transporte | **no**: Fase 1 sin empezar (14 tickets, rediseño de red) |
| el Jetson formateado y midiendo | **no**: depende de una acción física que el agente no puede hacer |

## Decisión

**Se emite `v4.0.3`.** Un tercer parche sobre la serie `4.0` en vez de un cambio de menor.

**El razonamiento del número.** La métrica **no subió**: cambió de definición. Pasar de 36,56 a 62,57
no es un avance del producto, es que ahora se mide otra cosa — «capacidad demostrada» en vez de
«fracción del plan cumplido». Presentar ese salto como «el proyecto mejoró un 71 %» sería exactamente
el error que el ADR 0059 denuncia. Bajo la definición nueva, **el proyecto no ha mejorado hoy**: lo que
ha mejorado es la capacidad de saber cuánto puede hacer.

Un cambio de instrumento es un parche. El menor (`4.1.0`) está reservado por el propio prompt para
cuando el motor y el Jetson estén.

## Lo que sí publica este release

1. **La cifra mide capacidad.** Cinco dimensiones, once ítems, cero de opinión.
2. **Investigar ya no resta.** Diez falsaciones valen 0,05 a favor.
3. **La cifra puede bajar.** Cuatro controles negativos probados; uno de ellos, el documento desfasado,
   se prueba con `check-capacity-gate.py` rompiendo el documento y comprobando que la puerta lo ve.
4. **El paso 26** obliga a que el documento y el cálculo no se separen.
5. **Un falso positivo corregido**: la detección de interfaces contaba un comentario «no implementado»
   como interfaz presente, 3 puntos regalados.

## Lo que este release NO hace, y se dice

- **No añade ni una capacidad al producto.** Cero líneas en `crates/` y en `python/hecate/`.
- **No mueve el motor.** La Fase 4 del prompt (14 tickets con medición antes/después) no se empezó.
- **No añade transportes.** El ítem `interfaces_de_primera` sigue en **0,400 (2 de 5)**, que es
  precisamente el valor que el prompt 72 quería subir. Ahora al menos está medido y se ve que baja.
- **No mide el Jetson.** La guía está escrita y es ejecutable; sin `uname -a` real, no cuenta.

## Por qué esto no es un fracaso del prompt

La Fase 0 era **bloqueante por diseño**, y era la que atacaba el problema real. Con ella hecha:

- La próxima capacidad que se añada **se verá en la cifra**. Antes no: el juez activo (+10,68 puntos)
  y el inventario de 151 tickets no movieron el número.
- Añadir WiFi hará subir `interfaces_de_primera` de 0,40 a 0,60 sin discusión posible: el script
  comprueba que existe `impl TransportStream for` en `wifi.rs`.
- Formatear el Jetson subirá `nodos_fisicos` de 0,333 a 0,667 porque el cálculo lee el `uname -a` del
  documento.

Eso es lo que cambia hoy: **las fases que faltan ya tienen un marcador que las mide**, y por primera
vez en cinco releases ese marcador puede subir sin que nadie tenga que decidir si el plan se cumplió.

## Consecuencias

- `Cargo.toml`, `CITATION.cff`, `metrics.json`, `README.md` y `CHANGELOG.md` a `4.0.3`.
- El backlog no cambia de forma: cinco abiertos (`C3`, `C4`, `D1`, `D2`, `D3`). Este prompt no cierra
  ninguno porque ninguna de sus fases dependientes se ejecutó.
- La siguiente release que se llame `4.1.0` tendrá que poder decir: motor medido con delta, al menos
  un transporte nuevo funcionando, y una segunda placa con `uname -a`.
