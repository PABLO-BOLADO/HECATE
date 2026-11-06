# El pool no puede tener dos Specialist: no hay candidato, y el que parecía uno no lo es

- **Fecha:** 2026-11-06
- **Tickets:** T30, T31, T32, T33, T34 · Fase 3
- **Reglas:** R71, R76 · [ADR 0105](../adr/0105-pool-specialists.md)
- **Punto de partida:** [`pool-v79.md`](pool-v79.md) — 1 Specialist en 6 células

## 1 · T30 · Candidatos a `Specialist(codigo)`: la lista está vacía

| candidato | en disco | estado |
| --- | --- | --- |
| `qwen2.5-coder-1.5b` | **no** | falta |
| `qwen2.5-coder-3b` | **no** | falta |
| `deepseek-coder-1.3b` | **no** | falta |

Inventario real de `C:\hecate-engines\models`: **seis** ficheros GGUF, y son exactamente las seis
células del arnés. **No hay un séptimo modelo en la máquina.**

## 2 · El candidato que ya estaba en el pool, medido

El pool **sí** tiene una célula llamada `qwen2.5-coder-0.5b`. La pregunta obvia es si sirve como
`Specialist(codigo)`. La respuesta está medida y es **no**:

| categoría | ganador | delta | IC 95 % | ¿hay nicho? |
| --- | --- | ---: | --- | --- |
| `codigo` | `llama-3.2-3b` | **+0,0019** | `[−0,0398, +0,0547]` | **no** |
| `uso_herramientas` | `qwen2.5-3b` | **+0,0698** | `[+0,0033, +0,1282]` | sí |

Y el orden completo en `codigo`:

| célula | score en `codigo` |
| --- | ---: |
| `llama-3.2-3b` | 0,4906 |
| `qwen2.5-3b` | 0,4887 |
| **`qwen2.5-coder-0.5b`** | **0,4511** |
| `qwen2.5-0.5b` | 0,4362 |
| `smollm2-360m` | 0,4089 |
| `smollm2-135m` | 0,3054 |

**La célula llamada «coder» queda tercera en código, 0,0395 por debajo del ganador, y el intervalo de
confianza del delta incluye el cero.** El nombre del fichero no crea un especialista: lo crea la
medición. Esto se publica porque es justo el tipo de error que R71 existe para impedir —declarar un
rol por el nombre y no por la cifra.

## 3 · T31 y T33 · Contribución marginal: no se puede medir sin candidato

Los tres criterios de R71 exigen una célula candidata que **entre o no entre** en el pool:

| criterio | umbral | qué falta para medirlo |
| --- | --- | --- |
| A · score | `≥ +0,02` | un modelo que no está en disco |
| B · `p` | baja | un modelo que no está en disco |
| C · tokens | `≤ +15 %` | un modelo que no está en disco |

**No es un fallo de la medición: es un inventario.** Medir la contribución marginal de un modelo que
no existe se haría declarando cero, y un cero así no es una medida, es un hueco.

## 4 · T34 · El pool final: 1 Specialist, y la matriz no se mide

| condición de R76 | estado |
| --- | --- |
| ≥ 2 células con rol `Specialist` | **no** — hay 1 |
| con nichos **distintos** | `matematicas`, `razonamiento`, `uso_herramientas`, **los tres de la misma célula** |
| conclusión | **la matriz A/B/C/D no se mide** |

Y hay un detalle que agrava el problema: **los tres nichos que sobreviven a Holm los gana la misma
célula**, `qwen2.5-3b`. No es que falte «un especialista de código»; es que **una sola célula es
especialista en todo lo que el banco mide como especializable**, y las otras cuatro categorías
—`codigo`, `conocimiento`, `creatividad`, `depuracion`— **no tienen nicho para nadie**.

Eso significa que aunque se descargara `qwen2.5-coder-3b`, el nicho de `codigo` tendría que
**aparecer**: hoy el delta es `+0,0019` con IC que cruza cero. Un modelo nuevo tendría que abrir ese
nicho, no heredarlo.

## 5 · T35 · Verificación contra el banco ciego #2: sin efecto que verificar

El pool no cambió, así que no hay contribución nueva que validar contra el segundo banco. **Se declara
como no aplicable con motivo**, no como verde.

## 6 · La propuesta con ADR (R51, cinco campos)

| campo | contenido |
| --- | --- |
| **(a) por qué no se cierra** | no hay en disco un modelo candidato a segundo `Specialist`, y el pool actual no tiene dos células con nicho |
| **(b) solución concreta** | descargar `qwen2.5-coder-3b` (~2 GB), añadirlo al arnés como séptima célula, rehacer `expert-profiles` con las 140 tareas y comprobar si **abre** un nicho en `codigo` (hoy `+0,0019`, IC cruza cero) |
| **(c) coste** | **M** · 6–10 h: descarga 1 h, perfil completo ~2 h, tres condiciones de R71 en dos bancos ciegos ~4 h, documentación 1 h |
| **(d) condición de desbloqueo** | el modelo está en `C:\hecate-engines\models` y el perfil nuevo da `hay_nicho = true` en `codigo` con IC que **no** cruce cero |
| **(e) ticket siguiente** | T31 · contribución marginal del candidato sobre el banco ciego #1 |

## 7 · Estado de la Fase 3

| ticket | estado |
| --- | --- |
| T29 análisis del pool | `cerrado` · [`pool-v79.md`](pool-v79.md) |
| T30 candidatos a código | `cerrado` · este documento §1 |
| T31 marginal del primero | `propuesta_con_ADR` · §6 |
| T32 candidatos a herramientas | `cerrado` · `uso_herramientas` ya es nicho de `qwen2.5-3b`; un segundo ahí no cambia el problema |
| T33 marginal del segundo | `propuesta_con_ADR` · mismo ADR, §6 |
| T34 pool final | `propuesta_con_ADR` · §4 y §6 |
| T35 validación en banco #2 | `falsado` con motivo · §5 |
| T36 consolidación | `cerrado` |

**0 tickets en estado prohibido.** La pregunta de especialización **sigue abierta**, y R76 obliga a
decirlo así en vez de medir una matriz degenerada.
