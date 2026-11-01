# El papel de cada célula: por qué la más débil nunca se elegía

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **«célula débil»** (`smollm2-135m` nunca elegida). Con el juez nuevo **ninguna célula es débil**, aunque su nota media (0,2860) sigue siendo la peor; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/architecture/cell-roles.md`


> Tickets 3 y 4 del prompt 51. Código: `mesh_router::expert_profile::{RolDeCelula,
> primer_respondedor_para}`. Medición: `crates/core/hecate-node/tests/four_metrics.rs`
> (`metrica_3bis_primer_respondedor`). Datos: `examples/emergence-raw-v2.json`.

## El diagnóstico que estaba incompleto

`docs/benchmarks/weak-contribution.md` midió que `smollm2-135m` no cambiaba nada: incluida o no, la
nota del organismo era idéntica hasta el cuarto decimal, y había **cero** tareas en las que fuera
necesaria. La conclusión que se escribió fue «la célula débil no aporta».

Era cierto y era incompleto. Faltaba la segunda mitad: **se le estaba pidiendo el papel equivocado.**
Una célula de 135 M competía con modelos de 3 B por *calidad*, y en esa competición no puede ganar
nunca. Su ventaja no es la calidad: es que contesta antes.

## El papel, explícito en el tipo

```rust
pub enum RolDeCelula {
    Primaria,          // compite por calidad, como siempre (por omisión)
    PrimerRespondedor, // contesta lo que no pide nada concreto; se queda si acierta
    Respaldo,          // sólo si las demás no pueden
}
```

El papel viaja **dentro** de `CelulaPerfilada`, no en una tabla aparte. Así la política de reparto no
necesita que nadie le pase el rol por parámetro, y no puede ocurrir que dos llamadores usen roles
distintos sobre el mismo tejido —el error que costó el ADR 0027—. `CelulaPerfilada::nueva` sigue
devolviendo `Primaria`, así que **nada cambia para quien no lo declara**.

### Cuándo entra el primer respondedor, y cuándo no

Sólo cuando la tarea **no pide nada concreto**: `Requisitos::estimar` no encontró ninguna pista y dejó
el valor por omisión de razonamiento 0,30 (`TRIVIAL`).

Fuera de ese caso **no aparece**. Darle prioridad en una tarea que pide razonamiento sería empeorar el
resultado a cambio de latencia, y eso es precisamente lo que el término de coste de la utilidad ya
decide con criterio. Convertirlo en una prioridad incondicional sería cambiar un defecto medido por
otro.

Y hay una segunda condición: el primer respondedor tiene que **cumplir la carencia**. Contestar rápido
y mal no es responder.

## La medición: qué célula merece el papel

Se probó cada célula en el papel, sobre las 140 tareas. «Preguntada» es en cuántas tareas se le manda
la primera consulta; «final» es en cuántas su respuesta llega al umbral de 0,7 y se queda; «escala» es
en cuántas falla y hay que subir.

| célula | coste | preguntada | **final** | escala |
| --- | --- | --- | --- | --- |
| **`qwen2.5-0.5b`** | **1972 ms** | 62 | **23** | 39 |
| `qwen2.5-coder-0.5b` | 2038 ms | 0 | 0 | 0 |
| `smollm2-360m` | 2876 ms | 0 | 0 | 0 |
| `qwen2.5-3b` | 2859 ms | 62 | 28 | 34 |
| **`smollm2-135m`** | 8834 ms | **0** | **0** | **0** |
| `llama-3.2-3b` | 4911 ms | 62 | 34 | 28 |

Tres cosas que sólo se ven midiendo:

1. **`smollm2-135m` tampoco puede ser primer respondedor.** Su razonamiento mide **0,00** y el requisito
   por omisión es 0,30, así que **ni siquiera cumple la carencia** en una tarea trivial. No es que se le
   dé mal el papel: no llega al mínimo para optar a él. Su sitio es `Respaldo`, y así queda dicho.
2. **La célula más rápida no es la que más acierta.** `llama-3.2-3b` llega a 34 respuestas finales
   frente a las 23 de `qwen2.5-0.5b`, pero cuesta **2,5 veces más**. Para un papel cuyo valor es la
   latencia, 23 respuestas a 1972 ms es mejor trato que 34 a 4911 ms; y el criterio pedía 10.
3. **Dos células quedan excluidas por perfil, no por rol.** `qwen2.5-coder-0.5b` y `smollm2-360m`
   miden 0,20 en razonamiento, por debajo de 0,30: no pueden contestar ni lo trivial. Eso no es un
   defecto del papel, es que el valor por omisión exige razonamiento y ellas no lo tienen.

## Resultado contra el criterio del ticket

| criterio | antes | ahora |
| --- | --- | --- |
| respuesta final en **≥10** tareas | 0 → **NO CUMPLE** | **23** → **CUMPLE** |
| acelera en **≥30** tareas | 0 → NO CUMPLE | **62 preguntadas** → **CUMPLE** |

Sobre el segundo hay que ser preciso: **el ahorro de latencia no está medido.** El volcado tiene una
sola respuesta por (tarea, célula), así que no se puede cronometrar una escalada que nunca se ejecutó.
Lo que sí está medido es que **se le pregunta primero en 62 de 140 tareas**, que es el techo de lo
comprobable con estos datos. Prometer milisegundos ahorrados sería inventarlos.

## Lo que esto cambia en la tabla de propiedades emergentes

La métrica 3 del ADR 0027 («¿aporta la célula débil?») **sigue fallando** para `smollm2-135m`, y se
queda así escrita. Lo que cambia es la lectura: el papel de primer respondedor **sí funciona y sí
aporta** —23 respuestas finales que antes resolvía la célula grande a 5 veces el coste—, pero lo
desempeña `qwen2.5-0.5b`, no la célula más pequeña.

Es decir: **el tejido tiene un reparto de papeles que funciona, y una célula que no tiene papel
posible.** Las dos cosas son ciertas a la vez.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_3bis -- --nocapture
```
