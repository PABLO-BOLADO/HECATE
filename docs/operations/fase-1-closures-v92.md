# Ronda 92 · acta de la fase 1 — el contrato de generación, caracterizado

> **Fase 1 cerrada: 8 de 8 tickets.** Estimado **6,0 h**; real **1,5 h** de una sola sesión.
> **Presupuesto ejecutado: 8 generaciones** (3 de T13 + 1 de calentamiento + 4 de T15), declaradas antes
> de lanzarlas (R124). No se ha re-medido ninguna falsación (R14).
>
> **Y la fase encontró algo que el enunciado no traía: el producto no usa plantilla de chat.** Es más
> grande que «falta la instrucción» y cambia el alcance del cableado de la fase 2.

## 1 · Los ocho tickets

| ticket | estado | artefacto | qué |
|---|---|---|---|
| **T10** | cerrado | `docs/operations/contrato-generacion-v92.md` | los **tres** contratos con su fichero y línea (§1) |
| **T11** | cerrado | `docs/operations/contrato-generacion-v92.md` | la instrucción literal y su `sha256` (§2) |
| **T12** | cerrado | `docs/operations/contrato-generacion-v92.md` | el camino del prompt, con líneas, y dónde NO insertar (§3) |
| **T13** | cerrado | `docs/operations/contrato-generacion-v92.md` | la plantilla del motor: **el hallazgo** (§4) |
| **T14** | cerrado | `docs/operations/contrato-generacion-v92.md` | el 3,07× citado de `latencia-v91.json`, no re-medido (§5) |
| **T15** | cerrado | `docs/operations/contrato-generacion-v92.md` | el coste en entrada: **−7 tokens** (§6) |
| **T16** | cerrado | `docs/operations/contrato-generacion-v92.md` | el sitio único: **fichero canónico + `include_str!`** (§7) |
| **T17** | cerrado | `docs/operations/fase-1-closures-v92.md` | esta acta |

## 2 · El hallazgo, con su tabla

Mismo modelo (`qwen2.5-coder-1.5b-instruct-q4_k_m`), misma tarea, `temperature 0`:

| # | camino | instrucción | tokens | ms | qué devuelve |
|---|---|---|---:|---:|---|
| A | `/completion` con `prompt` plano — **el producto hoy** | ninguna | **96** (tope) | 4 971 | `' Por ejemplo, 10:00, 12:30, etc. …'` en bucle |
| B | `/completion` con la instrucción **delante** | prepuesta | **96** (tope) | 5 166 | `' Responde con la hora.'` × 16 |
| C | `/v1/chat/completions` con `system` + `user` — **el banco** | mensaje de sistema | **6** | **633** | `'12:00'` |

**Tres consecuencias, las tres medibles:**

1. **Los 62,12 tokens son el tope, no la verbosidad.** El artefacto declara tope 64 y la media es 62,12:
   **el 97 %**. El modelo llena el tope continuando el texto.
2. **T19 leído al pie de la letra empeora el sistema.** «Un mensaje de sistema delante del prompt» en un
   endpoint de *completion* es prepender texto: el brazo B llena el tope repitiendo una frase. **La
   medición manda sobre el enunciado.**
3. **El arreglo es la plantilla de chat**, y con ella la instrucción es parte natural del mensaje.

**Y explica la calidad.** `calidad_del_banco` 0,5645 se mide con el banco, que usa plantilla. El producto
devuelve una continuación degenerada. El corolario de §1 del prompt —*toda cifra describe un sistema que
no existe*— resultó más grave de lo enunciado: **nunca se le ha pedido al modelo que responda.**

## 3 · El coste en entrada, y por qué el signo está al revés

| configuración | `prompt_tokens` |
|---|---:|
| sin mensaje de sistema | **59** |
| `system` vacío | **43** |
| `system` de un carácter | **44** |
| `system` con la instrucción | **52** |

- La base de la plantilla ChatML son **43** tokens.
- La instrucción ocupa **52 − 43 = 9** tokens.
- **Omitir el system no ahorra**: Qwen inyecta uno por defecto de **59 − 43 = 16** tokens.

> **La instrucción no cuesta 9 tokens: ahorra 7.** Se publica con el signo medido y no como «coste ~8»
> porque la ronda 91 ya pagó una vez por publicar un signo al revés.

**El coste verdadero de la ronda es otro y se declara aquí:** pasar a `/v1/chat/completions` añade ~43
tokens de plantilla por petición frente a un `prompt` plano. Se mide en la fase 4 con R139 y se resta del
ahorro; **no se estima en esta fase**.

## 4 · La decisión del sitio único (T16)

**Un fichero de texto versionado —`examples/instruccion-sistema.txt`— que el arnés lee en ejecución y el
binario incluye con `include_str!` en compilación.**

| opción | veredicto |
|---|---|
| (a) constante duplicada + check de igualdad | **descartada**: dos copias sincronizadas por un control es el patrón del ADR 0149 |
| **(b) fichero canónico** | **elegida**: una sola copia física, **no puede divergir porque no hay dos** |
| (c) variable de entorno | **descartada**: un contrato fuera del árbol no lo audita la puerta ni un agente nuevo |

Coste declarado de (b): recompila el crate cuando cambia el fichero (34 bytes, y solo cuando el contrato
cambia, que es justo cuando hay que re-medir), y la ruta de `include_str!` es relativa al fuente — la
puerta la comprueba y recalcula el `sha256`.

**El cambio de `measure-emergence.py` a leer ese fichero es de la fase 2 (T18)**, no de esta: hacerlo
antes de que exista el artefacto dejaría el check sin nada que medir. Y cuando se haga, **el valor no
cambia byte a byte** —se verifica con el `sha256`— así que las mediciones de las rondas 90 y 91 siguen
siendo del mismo sistema.

## 5 · Lo que la fase 2 hereda, ya decidido

| qué | dónde | por qué |
|---|---|---|
| la plantilla de chat **y** la instrucción | constructor del cuerpo, `llama_cpp.rs:77` | cubre los **cuatro** caminos de envío; insertar al entrar duplica en los remotos |
| banderas para las dos configuraciones | `IngressConfig` (`ingress.rs:1606`) | R3: A/B con el mismo binario |
| `/health` publica la activa y su `sha256` | `ingress.rs:5273`, como bloque aparte | el `json!` de `/health` «ya está en el límite de recursión del macro» (trampa escrita en el propio código) |
| el test de extremo a extremo | `tests/ingress.rs:68` ya arranca `serve --ingress` con el binario real | hay **45** tests ahí; el patrón existe y se copia |
| **NO** prepender al `prompt` | — | medido: empeora (brazo B) |

## 6 · Cifras de la fase

| cifra | antes | ahora | por qué |
|---|---:|---:|---|
| capacidad | 63,46 | **63,46** | la fase no cablea nada: no se cobra |
| generaciones ejecutadas | 0 | **8** | declaradas antes de lanzarlas |
| `docs_count` | 796 | **798** | este acta + el documento del contrato |
| tickets | 9/84 | **17/84** | 8 nuevos |
| `verify_steps` | 132 | **132** | no se añaden reglas en esta fase |

## 7 · Verificación de la fase

```bash
python scripts/estado-ronda.py            # RONDA 92 · SIGUIENTE FASE: 2
python scripts/check-constancia.py
python scripts/check-fase.py 1
bash scripts/preflight.sh
grep -n '"prompt": request.prompt' crates/core/mesh-worker-net/src/backend/llama_cpp.rs   # 78
grep -rn '"role"' crates/core/mesh-worker-net/src/backend/   # solo "user", openai.rs:92
```

**Ningún umbral se ha movido.** R38 sigue en +2,00, la ganancia por categoría en ≥3 con ≥+6, la correcta
en 0,70 y R71 intacta.
