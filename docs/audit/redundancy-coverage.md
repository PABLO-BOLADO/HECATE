# Esencialidad: ¿es posible siquiera la redundancia 6/6?

> Ticket 5 del prompt 51. Instrumento: `crates/core/hecate-node/tests/four_metrics.rs`
> (`metrica_2bis_esencialidad`). Datos: `examples/emergence-raw-v2.json`, 140 tareas × 6 células.
> Umbral de «resuelve»: contención ≥ 0,7.

## La pregunta, y por qué la métrica 2 no la respondía

La métrica 2 mide cuánto baja la nota al quitar una célula. Eso mezcla dos causas distintas:

- **no hay repuesto** — nadie más resuelve esas tareas;
- **el repuesto existe pero es peor** — hay cobertura, falta calidad.

La segunda se arregla con política. **La primera no se arregla con código**: si una tarea sólo la
resuelve una célula, ningún reparto puede salvarla cuando esa célula cae. Por eso hay que medirla
aparte antes de prometer una redundancia completa.

## La tabla

| célula | resuelve | **sólo ella resuelve** | ¿esencial? |
| --- | --- | --- | --- |
| `llama-3.2-3b` | 61 | **7** | **SÍ** |
| `qwen2.5-3b` | 53 | **2** | **SÍ** |
| `qwen2.5-0.5b` | 38 | **2** | **SÍ** |
| `qwen2.5-coder-0.5b` | 36 | **3** | **SÍ** |
| `smollm2-360m` | 30 | **3** | **SÍ** |
| `smollm2-135m` | 7 | **0** | no |

Las tareas exclusivas de cada una:

```text
llama-3.2-3b        m07 c03 k12 k15 x05 r10 r18   (7)
qwen2.5-coder-0.5b  k01 k02 k08                   (3)
smollm2-360m        c11 k18 d02                   (3)
qwen2.5-0.5b        c06 d07                       (2)
qwen2.5-3b          m02 r01                       (2)
smollm2-135m        —                             (0)
```

## La conclusión, que es una negativa

**Cinco de las seis células son esenciales.** La condición que el ticket pone para que la redundancia
6/6 sea alcanzable es que haya **como mucho dos** esenciales; hay cinco.

> **La redundancia 6/6 es imposible con estas células, y no por la política de reparto.** Quitando
> `llama-3.2-3b` se pierden siete tareas que ninguna otra resuelve, y no hay configuración de
> `shortfall_matching`, `utility_matching` ni de la cascada que las recupere: la respuesta no existe en
> el tejido.

Alcanzar 6/6 exige **capacidad, no política**: una tercera célula fuerte que cubra las 7 tareas de
`llama-3.2-3b`, otra que cubra las 3 de `smollm2-360m`, etc. Es una decisión de hardware (descargar y
medir más modelos), y se registra como tal en el ADR 0028 en lugar de simularse.

## Lo que sí se puede hacer, y es lo que hace el ticket 6

Que la redundancia **de capacidad** sea de grado 2 no significa que el organismo no tenga nada que
hacer ante una caída. Hay dos problemas distintos:

| problema | ¿se puede arreglar? | cómo |
| --- | --- | --- |
| una célula **cae** (timeout, proceso muerto) | **sí** | failover: reintentar en otra célula que cumpla |
| una célula **no existe** (capacidad retirada) | **no** | añadir células, no reescribir la política |

El primero es el que ataca `CellFailover` (ticket 6): cuando una célula deja de responder, la tarea
**no se pierde**, se reintenta en la siguiente que cumpla los requisitos. Eso no sube la redundancia a
6/6 —las 7 tareas de `llama-3.2-3b` seguirán sin repuesto— pero evita que una caída temporal se
convierta en un fallo de servicio.

## Lo que esto corrige de la tabla del ADR 0027

En `emergence-four-metrics.md` la redundancia figuraba como **parcial** con la lectura «las dos de 3 B
se cubren entre sí». Esta medición precisa el motivo: **no es que el reparto no sepa cubrirlas, es que
cinco de seis no tienen con qué**. Es una diferencia que importa, porque la primera se arregla
programando y la segunda comprando capacidad.

## Reproducir

```bash
cargo test -p hecate_node --test four_metrics metrica_2bis -- --nocapture
```
