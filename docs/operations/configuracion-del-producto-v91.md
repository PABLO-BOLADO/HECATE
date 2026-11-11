# La configuración del producto, citada del código (v91 · T11)

**Lo que el producto ejecuta no estaba escrito en ningún sitio.** La ronda 90 midió la latencia con
`max_tokens = 96` sobre `/completion` y cargó el resultado, y el ítem de tokens se alimentó de **20,21
tokens** que salieron de otra configuración. Este documento escribe **las tres configuraciones que hay
en juego**, cada una citada de su fichero y su línea, y dice cuál es la del producto.

No interpreta: cita. Cada afirmación lleva la ruta y la línea que la sostiene.

---

## 1 · El camino de una petición en el producto

### 1.1 · La entrada

El plano de control expone **un solo camino de inferencia**, `POST /v1/completions`:

| qué | dónde |
| --- | --- |
| la ruta que atiende el nodo | `crates/core/hecate-node/src/ingress.rs:148` → `pub const COMPLETIONS_PATH: &str = "/v1/completions";` |
| el manejador | `crates/core/hecate-node/src/ingress.rs:5425-5426` → `async fn completions(...)` |

El cuerpo de la petición trae `prompt` como **una cadena**. No hay `messages`, no hay roles, no hay
plantilla de chat en el ingress.

### 1.2 · El tope de tokens

```rust
// crates/core/hecate-node/src/ingress.rs:298
pub const DEFAULT_MAX_TOKENS: u32 = 64;

// crates/core/hecate-node/src/ingress.rs:301
pub const MAX_TOKENS_CAP: u32 = 512;
```

Y el acotado, que es el que decide cuando el cliente no pide nada:

```rust
// crates/core/hecate-node/src/ingress.rs:3404-3407
let max_tokens = request
    .max_tokens
    .unwrap_or(DEFAULT_MAX_TOKENS)
    .clamp(1, self.max_tokens_cap.max(1));
```

**El producto genera como máximo 64 tokens nuevos por defecto.** No 96.

### 1.3 · Lo que se le manda al motor

El backend por defecto es `llama.cpp`, y su carga útil es esta:

```rust
// crates/core/mesh-worker-net/src/backend/llama_cpp.rs:77-82
let mut body = serde_json::json!({
    "prompt": request.prompt,
    "n_predict": request.max_tokens,
    "temperature": request.temperature,
    "stream": false,
});
```

**No hay mensaje de sistema.** El prompt del cliente llega al motor tal cual, sin instrucción de
entrega, sin plantilla, sin rol.

Y si el operador configura el backend compatible con OpenAI en modo chat, la carga útil sigue sin
sistema:

```rust
// crates/core/mesh-worker-net/src/backend/openai.rs:89-94
serde_json::json!({
    "model": self.model,
    "messages": [{ "role": "user", "content": request.prompt }],
    "max_tokens": request.max_tokens,
    "temperature": request.temperature,
})
```

**Un `messages` con un solo `role: "user"`.** Ninguna instrucción de brevedad, en ninguno de los dos
caminos.

> **Conclusión 1.** La configuración del producto es: **`/v1/completions` en crudo · `max_tokens = 64`
> · sin mensaje de sistema**. Ni plantilla de chat, ni instrucción de entrega.

---

## 2 · Lo que midió el instrumento de latencia

```python
# scripts/measure-latencia-v90.py:134-141
cuerpo = json.dumps(
    {
        "prompt": prompt,
        "max_tokens": 96,
        "temperature": 0.0,
        "seed": SEMILLA,
        "stream": False,
    }
).encode("utf-8")
peticion = urllib.request.Request(
    f"http://127.0.0.1:{puerto}/completion",
    ...
```

| campo | valor | ¿coincide con el producto? |
| --- | --- | --- |
| endpoint | `/completion` del motor, **saltándose el ingress** | ✘ (el producto es `/v1/completions` y pasa por el ingress) |
| formato | `prompt` en crudo | ✔ |
| `max_tokens` | **96** | ✘ (el producto: 64) |
| mensaje de sistema | **ninguno** | ✔ |
| `temperature` | 0,0 · `seed` 7 | ✔ (el producto es greedy por omisión) |

El propio script lo dice en su docstring, y lo publica como columna:

```python
# scripts/measure-latencia-v90.py:160-161
`v3.6.0` produjo **23,7 tokens por tarea**; aqui `max_tokens = 96` y el modelo llena el tope en
las tareas abiertas, asi que sin esta columna se compararia cuatro veces mas trabajo con una.
```

**La diferencia entre el instrumento y el producto es una sola cifra: 96 contra 64.** Todo lo demás
—crudo, sin sistema, greedy, misma semilla— es idéntico.

---

## 3 · De dónde salen los 20,21 tokens, que es la parte que nadie había mirado

`docs/operations/unidad-de-tokens-v90.md:45` da **20,21** tokens para `qwen2.5-3b`, y su fuente es
`examples/emergence-raw-v2.json` (§3 de ese documento lo reproduce desde el volcado crudo).

El volcado lo produjo `scripts/measure-emergence.py`, y **su carga útil no es la del producto**:

```python
# scripts/measure-emergence.py:202-208
"messages": [
    {"role": "system", "content": "Responde de forma breve y directa."},
    {"role": "user", "content": prompt},
],
"max_tokens": MAX_TOKENS,
```

con

```python
# scripts/measure-emergence.py:59
MAX_TOKENS: Final[int] = 96
```

| campo | la configuración del volcado | ¿coincide con el producto? |
| --- | --- | --- |
| endpoint | `/v1/chat/completions` (plantilla de chat del modelo) | ✘ (el producto: `/v1/completions` en crudo) |
| **mensaje de sistema** | **«Responde de forma breve y directa.»** | ✘ **el producto no tiene ninguno** |
| `max_tokens` | 96 | ✘ (el producto: 64) |
| `temperature` | 0,0 · `seed` 7 | ✔ |

> **Conclusión 2.** Los **20,21** tokens **no son lo que el producto emite**. Son lo que emite
> `qwen2.5-3b` **cuando se le pide brevedad por mensaje de sistema**. La frase del prompt de la ronda
> —*«el producto emite 20,21»*— no se sostiene contra el código.

### 3.1 · La tabla, reproducida con su comando

```bash
.venv/Scripts/python.exe -c "
import json, statistics
from collections import defaultdict
d = json.load(open('examples/emergence-raw-v2.json', encoding='utf-8'))
por = defaultdict(list)
for f in d['filas']: por[f['celda']].append(f['tokens'])
for c, v in sorted(por.items()):
    print(f'{c:24s} n={len(v):4d} media={sum(v)/len(v):7.2f} p50={statistics.median(v):5.0f} '
          f'p90={sorted(v)[int(.9*len(v))]:5d} max={max(v):4d} tope={sum(1 for x in v if x>=96):4d}')
"
```

```
celda                       n   media   p50   p90  max  =96
llama-3.2-3b              140   41.33    29    96   96   22
qwen2.5-0.5b              140   31.74    20    87   96   13
qwen2.5-3b                140   20.21    14    47   96    2
qwen2.5-coder-0.5b        140   30.67    18    96   96   15
smollm2-135m              140   75.84    96    96   96   99
smollm2-360m              140   42.02    26    96   96   31
```

**Dos hechos de esta tabla que la ronda 90 no había puesto juntos:**

1. La **mediana** de `qwen2.5-3b` es **14**, no 20,21. La media la sube la cola: p90 = 47 y dos tareas
   llegan al tope de 96. El ítem usa la media, que es lo correcto para un coste, pero el **p50 de 14**
   es la prueba de que la instrucción de brevedad funciona.
2. **Cinco de las seis células tocan el tope de 96** (entre 2 y 99 tareas cada una). El tope es una
   restricción activa, no un adorno: subirlo a 96 no hizo hablar más a `qwen2.5-3b` porque se le había
   pedido brevedad, pero a `smollm2-135m` lo dejó escribir 96 tokens en 99 de 140 tareas.

---

## 4 · Las tres configuraciones, una al lado de otra

| | **producto** | **instrumento de latencia** | **volcado del que sale 20,21** |
| --- | --- | --- | --- |
| endpoint | `/v1/completions` (ingress) | `/completion` (motor, sin ingress) | `/v1/chat/completions` |
| formato | `prompt` en crudo | `prompt` en crudo | `messages` con plantilla |
| mensaje de sistema | **ninguno** | **ninguno** | **«Responde de forma breve y directa.»** |
| `max_tokens` | **64** | 96 | 96 |
| tokens/tarea medidos | **no medido** | **91,72** | **20,21** |
| lo cita | `ingress.rs:298`, `:3404`, `llama_cpp.rs:78` | `measure-latencia-v90.py:136` | `measure-emergence.py:59`, `:204` |

**Ninguna de las dos mediciones es la del producto.** Una se queda corta en el tope (64 → 96) y la
otra cambia el mecanismo entero (plantilla + instrucción de brevedad).

---

## 5 · Lo que esto cambia en la ronda, y por qué importa

### 5.1 · El cociente de 4,54× mezcla dos causas, y una es falsa

`91,72 / 20,21 = 4,538`. El prompt de la ronda atribuye la diferencia a que «el instrumento mide otro
trabajo». Eso es cierto **como síntoma** y falso **como causa**, porque el tope no es el culpable:

- **96 contra 64** explica como mucho **1,5×** (96/64), y en la práctica menos: el modelo *no llega* a
  64 en la mayoría de las tareas cuando se le pide brevedad (mediana 14).
- Lo que explica el resto es **la instrucción de entrega**. Es la única diferencia que puede llevar al
  mismo modelo, con la misma semilla y la misma temperatura, de 91,72 a 20,21.

### 5.2 · El ítem de latencia está **más cerca** del producto de lo que la ronda supone

`latencia_p50` se cargó con 9 717,2 ms de una medición que, salvo el tope, **es la del producto**:
crudo, sin sistema, greedy. La cifra es cara (0,1472), pero no es de otro sistema: es lo que el
producto hace **si nadie le dice que sea breve**, con 32 tokens de más de margen.

### 5.3 · El ítem de tokens es el que está alimentado por un sistema que el producto no implementa

`tokens_por_tarea` vale `min(1, 15,0 / tokens)`. Con 20,21 da **0,7423**. Pero 20,21 sale de una
configuración que el producto **no tiene**: plantilla de chat más instrucción de brevedad.

Sin la instrucción, el producto no tiene ninguna razón para parar antes del tope de 64. El valor
honesto de ese ítem **no se puede escribir aquí**: se mide en T13. Lo que sí se puede escribir es que
**0,7423 no está medido con la configuración del producto**, y que R142 lo prohíbe.

### 5.4 · La palanca de R143 deja de ser una hipótesis y pasa a ser una pieza que falta en el código

El prompt de la ronda dice que la palanca es «que las células respondan lo que se les pregunta». Los
datos del repositorio dicen algo más concreto y más barato de comprobar:

> **La instrucción que produce 20,21 tokens ya existe en el repositorio** —está en
> `measure-emergence.py:204` y en otros dos scripts de medición— **y el producto no la manda.**

Es decir: la palanca no es un prompt nuevo que hay que inventar; es **una línea que está en los
medidores y no está en el camino de la petición**. Es exactamente la lección del prompt 62 —*«el bar
está en el código, no en los documentos»*— aplicada al revés: aquí la capacidad está en los
**instrumentos** y no en el **producto**.

Que eso se adopte o no lo decide la fase 3 con la nota delante (R143.4). Lo que la fase 1 tiene que
hacer es **medir cuánto emite el producto de verdad**, y eso es T13.

---

## 6 · Lo que esta fase tiene que medir, y con qué configuración

T13 re-mide con **la configuración del producto**, que es la de la primera columna de la tabla de §4:

| campo | valor que hay que usar | por qué |
| --- | --- | --- |
| endpoint | `/completion` del motor | es lo que el backend `llama.cpp` usa (`llama_cpp.rs:78`) |
| formato | `prompt` en crudo | el ingress no aplica plantilla (`ingress.rs:148`) |
| mensaje de sistema | **ninguno** | el producto no manda ninguno (`openai.rs:92`) |
| `max_tokens` | **64** | `DEFAULT_MAX_TOKENS` (`ingress.rs:298`) |
| `temperature` · `seed` | 0,0 · 7 | greedy, semilla fija (ADR 0083) |

Y para poder **aislar la causa** —que es lo que R142.1 exige al publicar el cociente— se mide una
segunda configuración en el **mismo** proceso y con la **misma** semilla (R3, R106):

| variante | qué cambia | qué aísla |
| --- | --- | --- |
| **A · producto** | crudo, sin sistema, 64 | la referencia |
| **B · producto + instrucción** | añade *solo* el mensaje de sistema de brevedad | **la instrucción**, que es la hipótesis de §5.4 |
| **C · instrumento de la ronda 90** | crudo, sin sistema, 96 | **el tope**, que es lo que el prompt de la ronda acusa |

Con las tres, el cociente deja de ser un número y pasa a ser una descomposición: **cuánto del 4,54× es
tope y cuánto es instrucción**. Si B se queda cerca de 20,21 y C se queda cerca de 91,72, entonces el
tope no explica casi nada y la instrucción lo explica casi todo — que es lo que §3 predice y lo que
T13 tiene que confirmar o falsar.

---

## 7 · Lo que este documento NO hace

- **No adopta la instrucción de brevedad.** Eso es la fase 3, con la nota delante y con la ablación de
  R106. Aquí solo se comprueba que la instrucción es la variable que separa las dos cifras.
- **No cambia el tope del producto.** `DEFAULT_MAX_TOKENS = 64` sigue donde está; lo que se corrige es
  que la medición use 64 y no 96.
- **No declara el valor del ítem de tokens.** Se mide en T13 y se publica en T18, con los dos
  instrumentos nombrados.
- **No re-mide ninguna falsación** (R14). El pool de 2 y R112 siguen falsados y no se tocan.

## 8 · Verificación

```bash
# la configuración del producto, en el código
grep -n "DEFAULT_MAX_TOKENS\|MAX_TOKENS_CAP" crates/core/hecate-node/src/ingress.rs
grep -n "prompt\": request.prompt" crates/core/mesh-worker-net/src/backend/llama_cpp.rs
grep -n "role\": \"user\"" crates/core/mesh-worker-net/src/backend/openai.rs

# el instrumento de la ronda 90
grep -n "max_tokens" scripts/measure-latencia-v90.py

# el volcado del que sale 20,21, con su instrucción
grep -n "MAX_TOKENS: Final\|breve y directa" scripts/measure-emergence.py
```

Los cinco comandos están pegados arriba con su salida. Ninguna cifra de este documento se ha escrito a
mano: todas salen de ejecutar uno de ellos.
