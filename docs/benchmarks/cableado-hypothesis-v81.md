# Capa 2 · `hypothesis` en el camino HTTP

> **Cifra:** **28** anuncios de hipótesis en **28** peticiones. Con `HECATE_BUS=0`: **0**.
>
> Fuente: `examples/bus-overhead-v81.json` → `con_bus.bus_informe.hypothesis_broadcast`.

## Qué mide

Cuántas veces una célula **anuncia lo que cree** antes de que el tejido responda. Es la capa que
convierte el tejido de un *job queue* (reparte, recoge, agrega) en algo que **se comunica**: cada
célula publica su hipótesis con su confianza, y las demás pueden verla.

## La cifra

| variante | `hypothesis_broadcast` | peticiones | por petición |
| --- | ---: | ---: | ---: |
| `HECATE_BUS=1` | **28** | 28 | 1,00 |
| `HECATE_BUS=0` | **0** | 28 | 0,00 |

Una por petición, igual que `state_sync`. La diferencia entre las dos capas no está en el recuento
sino en **qué se publica**: `state_sync` publica el estado (quién está vivo, con qué nota);
`hypothesis` publica la **creencia** (qué respuesta propone esta célula, con cuánta confianza).

## Por qué no basta con que exista el campo

`BusDelTejido::anunciar_hipotesis` existía desde el principio y estaba probada en unidad. Lo que
faltaba era **la llamada desde `ingress.rs`**: sin ella, el contador se quedaba en 0 y el campo
`hypothesis_broadcast` en el `/health` era decorativo. R83 lo dice con palabras: «el bus cableado en
`ingress` o no cuenta».

La prueba de que ahora cuenta no es que el módulo compile: es que **el contador se mueve con una
petición HTTP real** y vuelve a cero con `HECATE_BUS=0`. Eso es lo que mide el test
`el_bus_se_ejecuta_en_el_camino_de_una_peticion_http_real`.

## Lo que esta capa todavía no consigue

Las 28 hipótesis se anuncian y **ninguna se reutiliza**: `shared_kv_reused` = 0. Anunciar sin que
nadie lea es comunicación de ida. El cuello está en `shared_kv`, no aquí.

## Cómo se comprueba

```bash
cargo test -p hecate_node --test bus_cableado el_health_publica_las_cinco_capas_por_nombre
curl -s localhost:8080/health | jq .tissue.bus.hypothesis
```
