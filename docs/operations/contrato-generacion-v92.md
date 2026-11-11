# Ronda 92 · el contrato de generación, caracterizado

> **Fase 1, tickets T10–T17.** Todo lo que sigue está **leído en el código** con su fichero y su línea,
> o **medido** en este equipo. Nada viene de memoria.
>
> **Presupuesto de generación de esta fase (R124): 8 generaciones.** 3 de T13 (los tres caminos), 1 de
> calentamiento y 4 de T15 (el coste en entrada, contando el control). Declarado antes de lanzarlas.

---

## 1 · T10 · Los tres contratos, uno por uno

El enunciado dice «dos». Son **tres**, y el tercero es el que mide la latencia.

| consumidor | instrucción de sistema | `max_tokens` | plantilla de chat | endpoint | tokens/tarea | fuente |
|---|---|---|---|---:|---|---:|---|
| `scripts/measure-emergence.py` (el banco) | **`Responde de forma breve y directa.`** | **96** | **sí** (ChatML del modelo) | `/v1/chat/completions` | **20,21** | `measure-emergence.py:59` (`MAX_TOKENS`), `:204` (mensaje), `:211` (ruta) |
| `crates/core/hecate-node/src/ingress.rs` (el producto) | **ninguna** | la del cliente, con tope **512** | **NO: prompt plano** | `/completion` del motor | **62,12** | `ingress.rs:3407` (el tope), `llama_cpp.rs:77` (el cuerpo), `llama_cpp.rs:31` (la ruta) |
| `scripts/measure-latencia-v90.py` (el arnés de latencia) | **ninguna** | **96** | **NO: prompt plano** | `/completion` | 91,72 | `measure-latencia-v90.py:136` (`max_tokens`), `:141` (la ruta) |

**Tres consumidores, tres contratos, y una sola métrica con el mismo nombre.** Es el defecto que R123
persigue, aplicado a la generación en lugar de a un fichero.

Y hay una diferencia que el enunciado **no** registra y que cambia la ronda: **dos de los tres no usan
plantilla de chat**. El banco sí. El producto no. El arnés de latencia tampoco.

---

## 2 · T11 · La instrucción del arnés, citada literal

```bash
$ grep -n "Responde de forma breve" scripts/measure-emergence.py
204:                    {"role": "system", "content": "Responde de forma breve y directa."},
```

| campo | valor |
|---|---|
| instrucción | `Responde de forma breve y directa.` |
| longitud | **34** caracteres |
| `sha256` (UTF-8, sin salto final) | `ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2` |
| consumidor | `scripts/measure-emergence.py:204`, **y nadie más en todo el árbol** |

---

## 3 · T12 · El camino del prompt en el binario

Rastreado desde el `POST` hasta el motor. **No hay `/v1/chat/completions` en el ingress**: la única
ruta es `POST /v1/completions`.

```
POST /v1/completions                                     ingress.rs:148 (la ruta)
  read_request                                           ingress.rs:5543
  dispatch                                               ingress.rs:5262
  completions → serde_json::from_slice::<PromptRequest>   ingress.rs:5426-5427
    complete                                             ingress.rs:3193
      complete_sin_puntuar                               ingress.rs:3375
        [router]  ─────────────────────────────────────────────────────────
          A) local    complete_locally                   ingress.rs:3690
                        → backend.complete               ingress.rs:3703
                          → llama_cpp.rs:77  {"prompt", "n_predict", "temperature", "stream"}
                          → POST /completion             llama_cpp.rs:31
          B) remoto   forward_once                       ingress.rs:3806
                        → PromptRequest re-serializado   ingress.rs:3823-3831
                        → POST {peer}/v1/completions     ingress.rs:3837
```

**El cuerpo que viaja al motor no tiene `messages`, ni `role`, ni `system`.** La prueba literal:

```rust
// crates/core/mesh-worker-net/src/backend/llama_cpp.rs:77
let mut body = serde_json::json!({
    "prompt": request.prompt,
    "n_predict": request.max_tokens,
    "temperature": request.temperature,
    "stream": false,
});
```

Y el único `"role": "system"` de `crates/**` **no existe**: el único rol que se construye es
`"role": "user"` en `mesh-worker-net/src/backend/openai.rs:92`, y solo para el dialecto OpenAI
(vLLM/MLC), no para llama.cpp.

### Dónde se podría insertar, y dónde **no**

| sitio | ¿es el camino? | por qué |
|---|:---:|---|
| `llama_cpp.rs:77` (constructor del cuerpo) | **sí** | cubre los **cuatro** caminos de envío de una vez: local, remoto simple, lectura replicada y Skill-MoE |
| `ingress.rs:5427` (al parsear) mutando `prompt` | **no** | se reenvía a los pares en `forward_once:3823`, así que un salto A→B→local la **duplicaría** |
| `ingress.rs:3369` `cableado.rs:407` `pregunta_derivada()` | **no** | **parece** un constructor de prompt (`format!("Resuelve el enunciado por el camino más corto…")`) y no lo es: la `PeticionRevision` se descarta con `let _peticion = …` y solo incrementa un contador de capa |
| `ingress.rs:3303` `sincronizar_bus()` | **no** | usa el prompt como shared KV del bus, no lo manda al motor |
| `mesh-router/src/cost.rs:16` | **no** | el prompt solo alimenta una estimación de coste (`PROMPT_PENALTY_MS`) |

**Cuatro caminos de envío, dos constructores de cuerpo** (`llama_cpp.rs:77` y `openai.rs:88`). Insertar
en el constructor cubre los cuatro; insertar al entrar cubre dos y duplica en los remotos.

---

## 4 · T13 · La plantilla de chat del motor — **el hallazgo que cambia la ronda**

El producto manda `prompt` **plano** a `/completion`. Ese endpoint de `llama-server` **no aplica la
plantilla de chat**: continúa el texto. Medido con el mismo modelo y la misma tarea por los tres caminos:

| # | camino | instrucción | tokens | ms | qué devuelve |
|---|---|---|---:|---:|---|
| **A** | `/completion` con `prompt` plano — **lo que hace el producto hoy** | ninguna | **96** (tope) | 4 971 | `' Por ejemplo, 10:00, 12:30, etc. Para responder, necesitarás calcular la diferencia…'` **en bucle** |
| **B** | `/completion` con la instrucción **delante** del prompt | prepuesta | **96** (tope) | 5 166 | `' Responde con la hora.'` **× 16** |
| **C** | `/v1/chat/completions` con `system` + `user` — **lo que hace el banco** | mensaje de sistema | **6** | 633 | `'12:00'` |

Modelo `qwen2.5-coder-1.5b-instruct-q4_k_m`, `temperature 0`, misma tarea, `--ctx-size 2048`.

### Lo que esto significa

1. **Los 62,12 tokens no son verbosidad: son el tope.** El artefacto de la ronda 91 declara *«crudo, sin
   sistema, **64 tokens**»* y la media medida es **62,12 = el 97 % del tope**. El modelo no escribe de
   más: **llena el tope continuando el texto**, porque nadie le ha dicho que empiece a responder.
2. **La solución del enunciado, sola, no funciona.** T19 pide «un mensaje de sistema delante del prompt
   del usuario». En un endpoint de *completion* no hay mensajes: prepender el texto (brazo B) **empeora**
   el resultado —degenera en repetir la última frase— y sigue llenando el tope.
3. **El arreglo correcto es la plantilla de chat**, y entonces la instrucción de sistema es parte natural
   de ella (brazo C: 6 tokens, 633 ms, la respuesta correcta).
4. **Y explica la calidad.** `calidad_del_banco` mide 0,5645 con el banco, que usa plantilla. El producto,
   sin plantilla, devuelve una continuación degenerada. **El corolario de §1 del prompt —«toda cifra
   describe un sistema que no existe»— es más grave de lo que el enunciado suponía:** no es que falte
   una instrucción, es que **nunca se le ha pedido al modelo que responda**.

### Qué se hace con esto

No se cambia el diseño de la ronda en caliente; se **amplía el alcance del cableado**:

- El ADR 0192 sigue siendo válido: el contrato es uno solo y se declara en un sitio. Lo que cambia es
  **cuál es el contrato**: instrucción de sistema **+ plantilla de chat**, no solo la instrucción.
- `R149` se cumple igual (un sitio, igualdad comprobada en la puerta), y la fase 2 (T18–T26) cablea
  **las dos cosas**. Se documenta como enmienda fechada al ADR, no reescribiéndolo.
- **P1 y P2 dejan de ser una apuesta**: con plantilla, la medición del diagnóstico ya da 6 tokens y una
  respuesta correcta. La ronda dirá si eso se sostiene en las 20 tareas.

---

## 5 · T14 · Qué cambia con la instrucción, medido en el arnés

**Ya está medido en la ronda 91 y no se re-mide** (R14, R138): el banco con instrucción da **20,21**
tokens; el producto sin ella, **62,12**. Cociente **3,07×**. Fuente: `examples/latencia-v91.json`
(`tokens_por_tarea_medidos` 62,12 · `cociente` 1,0).

Lo que esta fase **añade** es la explicación de ese 3,07×, que la ronda 91 no tenía: no es que la
instrucción haga escribir menos, es que **sin plantilla el modelo no responde**. La instrucción y la
plantilla vienen juntas; separarlas fue el error de diagnóstico de la ronda 91.

---

## 6 · T15 · El coste de la instrucción en tokens de entrada

Medido con `usage.prompt_tokens` sobre la misma tarea, por el camino del banco:

| configuración | `prompt_tokens` |
|---|---:|
| sin mensaje de sistema | **59** |
| `system` vacío (`""`) | **43** |
| `system` de un carácter (`"x"`) | **44** |
| `system` con la instrucción (34 caracteres) | **52** |

Leído con la aritmética delante:

- La base de la plantilla (ChatML + mensaje de usuario) son **43** tokens.
- La instrucción ocupa **52 − 43 = 9 tokens**. Ese es su coste real en el prefill.
- Pero **omitir el mensaje de sistema no ahorra**: la plantilla de Qwen **inyecta un system por defecto
  de 59 − 43 = 16 tokens**. Por eso «sin sistema» (59) es **mayor** que «con la instrucción» (52).

> **Conclusión, y es contraintuitiva: la instrucción no cuesta 9 tokens, ahorra 7.** Sustituye un
> system por defecto de 16 por uno de 9. Se declara así y no como «coste ~8 tokens» porque la cifra
> medida es negativa y publicarla al revés sería el error de signo de la ronda 91 otra vez.

**El único coste real de la ronda es distinto y hay que decirlo:** pasar de `/completion` a
`/v1/chat/completions` **sí** añade 43 tokens de plantilla por petición frente a los ~11 de un prompt
plano. Eso se paga en el prefill de cada petición y hay que restarlo del ahorro de salida. Se mide en la
fase 4 con el protocolo de R139, no se estima aquí.

---

## 7 · T16 · La decisión del sitio único

**Decisión: un fichero de texto versionado, `examples/instruccion-sistema.txt`, que el arnés lee en
tiempo de ejecución y el binario incluye con `include_str!` en tiempo de compilación.**

| opción | cómo | por qué se elige o se descarta |
|---|---|---|
| **(a)** constante duplicada en Rust y Python, con un check que compare | dos copias + puerta | **descartada.** Es «dos copias sincronizadas por un control»: el día que alguien salte el check, divergen en silencio. Es el patrón del ADR 0149 con una cadena en lugar de un campo |
| **(b)** fichero versionado que los dos leen | **una** copia física | **elegida.** Rust lo mete con `include_str!` (compile-time, determinista, sin IO en el camino de la petición); Python lo lee con `Path.read_text`. **No puede divergir porque no hay dos** |
| **(c)** variable de entorno | el valor no viaja en el árbol | **descartada.** Un contrato que no está en el repositorio no lo puede auditar la puerta ni un agente nuevo (ADR 0040) |

### El coste de (b), declarado

- **Recompila `hecate-node` cuando cambia el fichero.** Es un fichero de 34 bytes: el coste es el de
  cualquier `touch` sobre el crate, y solo ocurre cuando alguien cambia el contrato — que es exactamente
  cuando hay que re-medir (R149.4).
- **`include_str!` usa una ruta relativa al fuente.** Se comprueba en la puerta: el check busca el
  `include_str!` apuntando al fichero canónico y **recalcula su `sha256`**. Si alguien copia el texto al
  `.rs`, el check no encuentra el `include_str!` y se pone rojo.
- **La cadena deja de estar en `measure-emergence.py:204`.** Ese fichero pasa a leer el fichero
  canónico. El valor **no cambia byte a byte** —se verifica con el `sha256` antes y después— así que las
  mediciones de las rondas 90 y 91 siguen siendo del mismo sistema (R14: cambiar el instrumento se
  declara; aquí **no** cambia el instrumento, cambia dónde está guardada la constante).

### Lo que la puerta comprueba (R149.3), actualizado a esta decisión

`check-rules.py --solo-contrato-unico` extrae el texto del fichero canónico, recalcula su `sha256`,
compara con el declarado en `examples/contrato-generacion-v92.json`, y exige que el fuente Rust lo
incluya con `include_str!` **apuntando a ese fichero**. Autoprueba a la inversa: cambiar una letra en el
fichero canónico sin actualizar el `sha256` del artefacto lo pone rojo.

**El check cambia en la fase 2 (T18), en su propio ticket y con su reverse test.** Hoy (fase 1) el check
sigue en su rama de «hueco declarado» y no se toca: cambiar el instrumento antes de que exista el
artefacto dejaría la puerta sin nada que medir.

---

## 8 · T17 · Lo que esta fase cierra y lo que deja

| ticket | artefacto | estado |
|---|---|---|
| T10 | §1 de este documento | cerrado |
| T11 | §2 | cerrado |
| T12 | §3 | cerrado |
| T13 | §4 — **el hallazgo** | cerrado |
| T14 | §5, citado de `latencia-v91.json` | cerrado |
| T15 | §6, medido | cerrado |
| T16 | §7, decidido | cerrado |

**Lo que la fase 2 tiene que construir, ya sabido:** plantilla de chat **+** instrucción de sistema, en
el constructor del cuerpo (`llama_cpp.rs:77`) o en el adaptador, con banderas para las dos
configuraciones (R3), `/health` publicando la activa, y el test de extremo a extremo con su negativo.

**Lo que la fase 2 NO debe hacer:** prepender la instrucción al `prompt` plano. Está medido que empeora
(brazo B). El enunciado lo sugiere en T19 y **la medición manda sobre el enunciado**.

## 9 · Verificación de la fase

```bash
grep -n "Responde de forma breve" scripts/measure-emergence.py   # 204, hasta la fase 2
grep -rn '"role"' crates/core/mesh-worker-net/src/backend/      # solo "user" (openai.rs:92)
grep -n '"prompt": request.prompt' crates/core/mesh-worker-net/src/backend/llama_cpp.rs  # 78
.venv/Scripts/python.exe scripts/check-rules.py --solo-contrato-unico   # hueco declarado
```
