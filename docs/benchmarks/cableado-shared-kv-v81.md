# Capa 3 · `shared_kv` en el camino HTTP

> **Cifra:** **28** contextos compartidos en 28 peticiones, y **0 reutilizados**.
>
> Fuente: `examples/bus-overhead-v81.json` → `con_bus.bus_informe.shared_kv` y
> `con_bus.bus_informe.shared_kv_reused`.

## Qué mide

Dos cosas distintas, y por eso son dos campos:

- **`shared_kv`**: cuántas veces se **publica** un contexto compartido.
- **`shared_kv_reused`**: cuántas veces un contexto publicado **se recupera** y se usa.

## La cifra

| variante | `shared_kv` | `shared_kv_reused` | peticiones |
| --- | ---: | ---: | ---: |
| `HECATE_BUS=1` | **28** | **0** | 28 |
| `HECATE_BUS=0` | **0** | **0** | 28 |

Se publica 28 de 28. Se reutiliza **cero**.

## La lectura, que es la incómoda

La capa **corre** — R83 se cumple: hay un camino, `compartir_contexto` se llama desde `ingress`, el
contador se mueve. Y la capa **no sirve todavía**: publicar sin que nadie recoja es escribir en un
sitio que nadie lee.

Esto es exactamente lo que R82 prohíbe cerrar con `artefacto`. El veredicto no es «la capa no
funciona»: es **«la capa funciona y el aprovechamiento es 0, y ese es el cuello»**. Nombrarlo es lo
accionable; cerrar la línea, no.

## Por qué es 0 y no un fallo

Cada petición abre su propio `ContextoCompartido` en un `Mutex<Option<...>>` que dura lo que dura la
petición. En un nodo único, ninguna otra petición concurrente llega a leerlo antes de que se cierre.
Reutilizar exige **dos células vivas en el mismo instante**, y hoy el pool tiene dos `Specialist`
pero el nodo no las tiene sirviendo en paralelo sobre el mismo contexto.

**El cuello es la concurrencia del pool, no la capa.** El plan de la ronda 83 es medirlo con dos
peticiones solapadas y ver si `shared_kv_reused` se mueve; si no se mueve, el cuello no era ese.

## La comprobación de integridad

`recuperar_contexto` verifica el **hash** del contexto antes de devolverlo. Un contexto que cambió
por debajo se descarta en vez de usarse: compartir estado mutable sin verificación es cómo se
propaga un error en lugar de una respuesta.

## Cómo se comprueba

```bash
curl -s localhost:8080/health | jq .tissue.bus.shared_kv, .tissue.bus.shared_kv_reused
cargo test -p hecate_node --lib cableado   # 15 tests de unidad
```
