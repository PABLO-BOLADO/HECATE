# La referencia en el camino de la petición: puntuar con origen, no enrutar distinto

> Ticket 3 del prompt 61. **Tercera capacidad en `main`.** Y la premisa del ticket era falsa, en un
> punto que cambia lo que se entrega.

## La premisa falsa

El ticket pide:

> Usar `PoliticaDeRepartoConReferencia` como política por defecto cuando la tarea tiene referencia:
> `PoliticaDeRepartoConReferencia::new(defecto).with_referencia(referencia)`.

Dos problemas, los dos comprobados con `git grep` y lectura del código.

### 1. `with_referencia` no existe, y no podría existir así

La API real (`crates/core/mesh-router/src/fallback_policy.rs:714-800`):

```rust
pub fn nueva(defecto: impl Into<String>) -> Self
pub fn con_desvio(desvio: DesvioConocido) -> Self
pub fn con_umbral(umbral: f32) -> Self
pub fn puntuar(&self, referencia: Option<&str>, valor: f32) -> Nota
```

**No hay `with_referencia`.** Y `elige()` es literalmente **idéntico** a
`PoliticaDeRepartoConFallback::elige`: lo dice su propio docstring, «la referencia cambia la confianza
de las notas, no la regla de decisión».

Es decir: **la política con referencia no decide distinto según haya referencia.** Lo que hace es
marcar cada nota como `de_referencia` (confianza plena) o `sin_referencia` (confianza topada por
debajo del umbral). El «con referencia» del nombre se refiere a **con qué se puntúa**, no a cómo se
elige.

### 2. `ingress` no enruta por `Requisitos`

```text
$ git grep -c "PoliticaDeRepartoConReferencia" -- crates/core/hecate-node/src/
(sin resultados)
```

`ingress.rs` enruta a **peers por calidad relativa** (`PeerReliability`), no a **células por perfil**.
No maneja `CelulaPerfilada` ni `Requisitos`. Meter la política ahí exigiría introducir el modelo de
perfiles en el ingress, que es reescribir el organismo — justo lo que la REGLA DE NO DESVIACIÓN
prohíbe.

## La corrección: integrar la mitad que sí aplica

La política tiene **dos mitades** y sólo una pertenece a este camino:

| Mitad | Dónde aplica | ¿Entra en `ingress`? |
| --- | --- | --- |
| **`elige(requisitos)`** — decidir célula | `mesh_router`, con 140 tareas offline | **no**: `ingress` no enruta así |
| **`puntuar(referencia, valor)`** — decidir confianza de la nota | el nodo que puntúa respuestas | **sí**, y es lo que se envió |

## Lo enviado a `main`

| Fichero | Qué añade |
| --- | --- |
| `crates/core/hecate-node/src/ingress.rs` | `PromptRequest::referencia: Option<String>`; `medir_calidad` construye la `Nota` con su origen; `PeerReliability::registrar_calidad_con_prompt_y_nota`; la referencia se propaga a la petición reenviada. 4 tests nuevos |

`git diff` toca `crates/core/hecate-node/src/ingress.rs`, así que el ticket **cuenta**.

## Qué hace exactamente la confianza

Cuando entra una nota con confianza `c < 1`, el cociente relativo se interpola hacia el neutro
**antes** de entrar en la EWMA y en el estimador bayesiano:

```text
cociente_ponderado = 1 + c · (cociente − 1)
```

- `c = 1` → el cociente pasa intacto (nota con referencia).
- `c = 0` → la observación no mueve el orden.

**Una nota sin referencia informa menos sin mentir.** Sigue contando para la media del prompt —es una
medida real de esa respuesta— pero no arrastra el orden del router como si fuera una comparación
contra algo.

### Por qué no se descarta la nota sin referencia

Descartarla dejaría a los pares **sin medida** cuando el cliente no manda referencia, y el desempate
volvería a la latencia pura. Ponderar y descartar no son lo mismo: el ADR 0031 se equivocó
precisamente por no distinguir «no vale» de «vale menos».

## Los tests, que son el criterio de aceptación

| Test | Qué fija |
| --- | --- |
| `una_nota_con_referencia_pesa_mas_que_una_sin_ella` | con 0,9, la nota con referencia entra con cociente 1,8 y la sin referencia queda por debajo **pero por encima de 1,0** |
| `la_referencia_no_puede_subir_la_confianza_de_una_nota_sin_referencia` | el techo lo pone el tipo, no el llamante; `sirve_para_desviar()` es `false` sin referencia |
| `una_peticion_sin_referencia_se_comporta_exactamente_como_antes` | la nota **absoluta** de `/health` es la de la respuesta, no la ponderada |
| `la_referencia_viaja_en_la_peticion_reenviada` | se serializa cuando existe y **no se inventa un nulo** cuando no |

## El criterio de detención del ticket

El ticket dice: «si el score sin referencia baja >1 punto, se hace opt-in».

**No baja nada, y hay un test que lo fija.** Con `referencia: None` la media absoluta del par es
exactamente la de antes (`0,8` medido, `0,8` leído). Lo único que cambia es **cuánto pesa** esa nota
en el orden relativo, que es el objetivo.

No hace falta hacerlo opt-in, así que no se añadió ningún flag: un flag que no protege de nada es
una configuración más que mantener.

## Por qué no hay tabla de score con/sin referencia

El ticket pide «score con referencia ≥ score actual + 2 puntos». **Esa medición no tiene sentido en
este camino**, y decirlo es más útil que producir un número:

`ingress` no elige célula, así que no hay «score de la política» que comparar. Lo que hay es una
**nota por respuesta**, y su efecto sobre el orden solo se ve ejecutando un enjambre real con
respuestas reales. El score de la política con referencia (+49,9 % del margen) se midió donde toca:
en `metrica_19`, sobre 140 tareas con `Requisitos`, y sigue publicado en
`docs/benchmarks/fallback-con-referencia.md`.

Inventar un «+2 puntos» en el ingress habría sido medir una cosa y publicar otra.

## Lo que queda abierto

- **El banco de tareas en producción.** Sin él, la referencia la manda el cliente y su calidad es la
  que sea. Un cliente que mande una referencia mala produce notas con confianza plena y valor
  equivocado, y el nodo no puede distinguirlo.
- **El `evaluador` sigue sin comparar contra la referencia.** `QualityEvaluator::score(prompt, texto)`
  no recibe la referencia: puntúa plausibilidad. Que la nota se **etiquete** como de referencia no la
  convierte en una comparación. Marcarla con confianza plena es correcto según el contrato del tipo,
  pero el contrato del evaluador tendría que crecer para puntuar de verdad contra ella.
- **La mitad de «elegir»** sigue viviendo offline, en `metrica_19`. Llevarla al camino de la petición
  exige que el ingress enrute por perfiles, y eso es otra decisión de arquitectura.
