# Prompt 67 · T1 — Baseline y las tres premisas del enunciado que no se sostienen

> El prompt 67 pide confirmar el estado antes de nada y dice cuatro cifras. **Tres no son
> correctas**, y dos de ellas cambian el objetivo del release. Se demuestran aquí, antes de
> escribir código, porque las tres afectan a lo que se va a medir.

## 1 · Lo que sí es correcto

| cifra del enunciado | medido | ¿coincide? |
| --- | --- | --- |
| `verify.sh` 23/23 | **23 pasos**, verde (ver §5) | sí |
| 1312 tests Rust | **1312** | sí |
| 776 tests Python | **776** | sí |
| 253 documentos | **253** | sí |
| 40 ADR | **40** | sí |
| progreso 37,06 % | **37.06** | sí |

Es la segunda vez en tres prompts que el estado de partida coincide. Las seis cifras se confirman.

## 2 · Premisa falsa nº 1 — el tag no está donde dice el enunciado

> «Tag **`v3.9.0-rc2`** sobre `bca1aab` (el que verificó)»

```console
$ git rev-list -n1 v3.9.0-rc2
be41217dcd9d7c6865dde180ac988981442881c2
$ git describe --tags
v3.9.0-rc2
```

El tag apunta a **`be41217`**, no a `bca1aab`. No es un error de nadie: después de `bca1aab` hubo
tres commits más (`d91c6fe` el comentario de bash, `125fb4e` el split del corpus, `be41217` la
anotación del tag) y **el tag se recolocó sobre el último que pasó `verify.sh`**, que es la regla que
el propio proyecto escribe en `docs/adr/0040-non-negotiable-rules.md`. `bca1aab` **nunca fue el
commit final del prompt 66**: fue el último con código de medición, no el último verificado.

`git describe --tags` devuelve el tag **sin sufijo `-N-gXXXX`**, que es la comprobación de que
apunta exactamente a `HEAD`. Si el enunciado se hubiera tomado al pie de la letra, este prompt
habría empezado buscando un desfase que no existe.

**Corrección:** el estado de partida es `HEAD = be41217 = v3.9.0-rc2`, árbol limpio, `origin/main` al
día.

## 3 · Premisa falsa nº 2 — `metrica_27` no mide la cascada

> «`metrica_27_tesis` mide la cascada con verificación y da 0,6009. `metrica_27` es ahora la métrica
> **del release**. Necesita tres cosas: (a) que mida la vía A también…»

```console
$ git grep -n "fn metrica_2[78]" -- crates/core/hecate-node/tests/four_metrics.rs
crates/core/hecate-node/tests/four_metrics.rs:5974:fn metrica_27_tesis() {
crates/core/hecate-node/tests/four_metrics.rs:6221:fn metrica_28_hibridos() {
```

Son **dos métricas distintas** y miden cosas distintas:

| métrica | qué mide | qué publica |
| --- | --- | --- |
| `metrica_27_tesis` | la tesis: constante, `ODAR`, `utility_matching`, oráculo | **0,5645 · 0,5645 · 0,5282 · 0,6154** — sin cascada |
| `metrica_28_hibridos` | los dos híbridos: coste en la ordenación y **cascada con verificación** | **0,6009** con fracción 0,50 |

El **0,6009 es de `metrica_28`**, no de `metrica_27`. `metrica_27` no contiene la cascada ni podría:
mide políticas que eligen **una** célula por tarea, y una cascada elige **dos respuestas**.

**Por qué importa más de lo que parece:** el ticket T5 pide «extender `metrica_27`» para que mida la
vía A. Si se hace literalmente, se mete la cascada en la métrica de la tesis y se rompe la propiedad
que la hace honesta —que compara **una** política contra **una** constante al mismo coste—. Lo que se
hace en T5 es **extender `metrica_28`**, que es la que ya mide la cascada, y dejar `metrica_27`
intacta. Se documenta la desviación en su ticket.

**Corrección:** la métrica del release es **`metrica_28_hibridos`**, y su fila de la cascada es la que
el gate de la Regla 16 tiene que proteger.

## 4 · Premisa falsa nº 3 — «tokens ≤ 20,2 (los de la constante)»

> «El objetivo medible actualizado es: `score_organismo ≥ 0,6009` con `tokens ≤ 20,2` **(los de la
> constante)** y `latencia_p50 ≤ 2859 ms` (los de la constante).»

```console
$ cargo test -p hecate_node --test four_metrics metrica_27_tesis -- --nocapture
constante                           0.5645     11.8   2859.1
```

**Los tokens de la constante son 11,8, no 20,2.** La latencia sí coincide (2859,1 ms). La etiqueta
«los de la constante» es correcta para la latencia y falsa para los tokens.

De dónde sale 20,2: es la cascada con fracción 0,75 (24,4 tokens) menos 4, o la de 0,50 (21,2) menos

1. No corresponde a ninguna medición del repositorio. Y hay una **contradicción interna** en el
propio enunciado:

| sitio | objetivo de coste de la vía A |
| --- | --- |
| Regla 0 y Regla 17 | `tokens ≤ 20,2` → **−4,7 %** frente a los 21,2 actuales |
| §Visión a corto plazo (`v4.0`) | «reducción del coste de la cascada **≥ 30 %**» → `tokens ≤ 14,8` |

Los dos no pueden ser el objetivo a la vez, y la diferencia entre ellos es de un factor 6 en el
esfuerzo. **Se adopta el más exigente y se declara**: el objetivo de la vía A es `tokens ≤ 14,8`
manteniendo `score ≥ 0,6009`, porque es el que el propio prompt escribe como condición de la `v4.0`
y porque `≤ 20,2` no es un objetivo, es un redondeo. Si solo se alcanza `≤ 20,2`, se publica como
**parcial**, no como cumplido.

## 5 · Los cuatro números, y las tres conclusiones del ADR 0042

Medidos con `metrica_27_tesis` y `metrica_28_hibridos` sobre `examples/emergence-raw-v2.json`
(840 respuestas reales, 140 tareas, 6 células, juez `EmbeddingJudge`), sin llamar a ningún modelo:

| fila | score | tokens | p50 (ms) | desvíos |
| --- | ---: | ---: | ---: | ---: |
| constante (`qwen2.5-3b`) | 0,5645 | **11,8** | 2859,1 | 0 |
| `ODAR` (producción) | 0,5645 | 11,8 | 2859,1 | **0** |
| `utility_matching` | 0,5282 | 15,5 | 2602,8 | 60 |
| oráculo | 0,6154 | 16,5 | 2140,8 | 75 |
| **cascada + confianza (0,50)** | **0,6009** | 21,2 | 3129,5 | — |

**Las tres conclusiones del ADR 0042, con su cifra:**

1. **Enrutar por señal previa está falsado.** `ODAR` elige la misma célula en las 140 tareas; su score
   es el de la constante hasta el último decimal.
2. **`utility_matching` pierde** 6,4 % y paga 32 % más de tokens. El perfil de la tarea mide
   *parecido*, no *acierto*.
3. **El margen existe y no está al alcance.** +0,0509, con las cinco células no constantes ganando 74
   de 140 tareas. Lo que falta es una señal, no una calibración.

Y una cuarta que el ADR 0042 dejó abierta y el prompt 66 cerró:

1. **Una de las tres candidatas de reapertura ya está falsada.** `perplejidad_ncm` predice dónde
   falla la constante con **AUC 0,4991**, que es azar (`examples/ncm-surprise.json`).

## 6 · El estado de las tres vías

| vía | qué pide | estado real hoy | bloqueo |
| --- | --- | --- | --- |
| **A · eficiencia de la cascada** | 0,6009 con `≤ 14,8` tokens | 0,6009 con **21,2** | ninguno: es cálculo sobre datos existentes |
| **B · paralelismo** | p50 ≤ 1430 ms con dos nodos | **no medido** | sin dos nodos reales; `mesh-net-emulator` no es hardware (Regla 15) |
| **C · hardware** | `uname -a` de 2 placas | **0 %** | sin placas ni ARM64 compilado nunca |

La única vía que se puede recorrer **hoy, sin comprar nada**, es la A. Las otras dos no dependen de
código.

## 7 · Las capacidades activas, y las que existen sin activar

| capacidad | ¿en el camino de la petición? | evidencia |
| --- | --- | --- |
| juez por embeddings | **sí** | `metrica_24`: 0,5645 frente a 0,4578 del ciego |
| `ODAR` (`mu − λσ`) | **sí, y es el defecto** | `calidad_ajustada_de`; 0 desvíos en 140 tareas |
| cascada conformal | **sí, opt-in** | `--cascade-conformal <α>` |
| Thompson Sampling | **no, apagado por omisión** | `--routing-policy thompson`; su efecto no se ha medido |
| **cascada con verificación** | **no — vive en el arnés** | `metrica_28_hibridos`; **es lo que la vía A tiene que llevar a `ingress`** |

La última fila es la que ordena este prompt. La cascada que llega a 0,6009 **no está en el binario**:
está en `four_metrics.rs`. Ningún operador puede pedirla. Eso es exactamente lo que la Regla 8
prohíbe y lo que la Fase 1 tiene que arreglar.

## 8 · Lo que este baseline NO dice

- **No dice que la vía A vaya a funcionar.** Dice que es la única que hoy no está bloqueada por algo
  que no sea código.
- **No dice que la cascada sea barata.** Su coste de 21,2 tokens es un 80 % sobre el de la constante, y
  la condición de la tesis (`tokens ≤ 11,8`) le es **imposible por construcción**: paga la respuesta
  barata en todas las tareas. La vía A no persigue la tesis, persigue un presupuesto.
- **No mide nada nuevo.** Todo lo de §5 estaba publicado en
  [`thesis-v39.md`](../benchmarks/thesis-v39.md) y [`hybrid-2-v39.md`](../benchmarks/hybrid-2-v39.md).
  Este documento los junta porque el prompt 67 los cita con dos errores.
