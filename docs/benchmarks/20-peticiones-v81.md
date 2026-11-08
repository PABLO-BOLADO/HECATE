# Veinte peticiones seguidas · el contador que no miente

> **Lo que este documento responde:** ¿el contador del bus cuenta **peticiones** o cuenta **una**?
>
> Fuente: `crates/core/hecate-node/tests/bus_cableado.rs` ·
> `tres_peticiones_dejan_tres_cuentas_y_no_una`

## 1 · El test, y por qué existe

Un contador que se incrementa una sola vez —o que se reinicia por petición— es un contador que dice
«el bus corrió» cuando lo que hay que decir es **cuántas veces corrió**. La diferencia solo se ve
con más de una petición.

```rust
// tres peticiones de verdad contra el mismo nodo
for _ in 0..3 { cliente.post("/v1/chat/completions", ...).await; }

let informe = bus.informe();
assert_eq!(informe.state_sync, 3);
assert_eq!(informe.hypothesis_broadcast, 3);
assert_eq!(informe.shared_kv, 3);
```

**3 peticiones → 3 cuentas.** No 1, no 6.

## 2 · El patrón completo, medido con 28

| peticiones | `state_sync` | `hypothesis` | `shared_kv` | `layers_run` |
| ---: | ---: | ---: | ---: | ---: |
| 3 (test) | 3 | 3 | 3 | 3 |
| 28 (A/B) | **28** | **28** | **28** | **3** |
| 28 con `HECATE_BUS=0` | **0** | **0** | **0** | **0** |

La relación **1:1** en las tres capas que corren es lo que hace que el número signifique algo: si
fuera 28 en `state_sync` y 14 en `hypothesis`, la capa 2 estaría en un camino que a veces no se
recorre, y eso es exactamente lo que R83 prohíbe.

## 3 · Lo que el test caza que el unitario no

Los **15 tests de unidad** del `BusDelTejido` prueban los métodos: `sincronizar_estado` incrementa,
`anunciar_hipotesis` incrementa, y cada uno lo hace **una vez por llamada**.

Lo que no pueden probar es que **el camino HTTP llame a cada método una vez por petición**. Eso
necesita un servidor de verdad, un cliente de verdad y tres peticiones seguidas. Es la diferencia
entre «la función suma bien» y «la función se llama» — la misma diferencia que la ronda 80 pagó
cuando el bus tenía 15 tests verdes y **cero** ejecuciones.

## 4 · El error que este test encontró primero

La primera versión de `sincronizar_estado` solo incrementaba cuando **se aceptaba un estado**. En un
nodo sin pares, ningún estado entraba: el contador quedaba en **0** y «el bus no corre» era
indistinguible de «corre y no hay con quién».

Fue el test de extremo a extremo el que lo vio en su **primera** corrida:

```rust
let antes = bus.informe().capas_ejecutadas();   // 0
// una petición HTTP real
let despues = bus.informe().capas_ejecutadas(); // 0  ← debía ser 3
```

**El contador ahora mide ejecuciones de la capa.** Cuántas células hay en la pizarra lo dice
`cells_on_board`, que es otro campo y responde otra pregunta.

## 5 · Cómo se reproduce

```bash
cargo test -p hecate_node --test bus_cableado
HECATE_BUS=0 cargo test -p hecate_node --test bus_cableado   # el control
```

> `-p hecate_node` con **guion bajo**: ese es el nombre del paquete. `hecate-node` con guion es el
> nombre del `[[bin]]`, y `cargo test -p hecate-node` falla con «package not found». Cuesta veinte
> minutos la primera vez.
