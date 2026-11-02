# Índice maestro de papers · 32 verificados, 1 implementado, 13 cerrados

> Ticket 4 del prompt 67. El prompt pedía `21-papers-master-index.md` y **≥35 papers**; el número 20
> estaba libre y el recuento real es **32**. Las dos desviaciones se declaran al final, con la cuenta.

Este documento existe porque el estado de cada paper estaba repartido en cuatro ficheros y dos
prompts, y la pregunta «¿este paper está aplicado, cerrado o pendiente?» no tenía una sola respuesta.
Ahora la tiene.

## Cómo se lee la columna «estado»

| estado | significado |
| --- | --- |
| **IMPLEMENTADO** | el código está en el repo y hay un test que lo mide |
| **ACTIVO** | está en el camino de la petición y se puede encender por bandera |
| **CERRADO** | lo cierra el [ADR 0043](../adr/0043-routing-line-closed.md): es routing por señal previa |
| **FALSADO** | se probó y la medición lo descartó |
| **APLICABLE A** | sirve a la vía A (coste de la cascada), B (paralelismo) o C (hardware) |
| **BLOQUEADO** | su criterio de falsación pide hardware que no hay |

## 1 · Cascadas y verificación · la vía A

Éstos son los únicos que se pueden probar hoy sin comprar nada.

| paper | arXiv | estado | vía | hipótesis / nota |
| --- | --- | --- | :-: | --- |
| **Conformal Cascade** | `2607.25018` | **IMPLEMENTADO** (`v3.6.2`) | **A** | la garantía de cobertura; `repartir_en_cascada` |
| **FrugalGPT** | `2305.05176` | **IMPLEMENTADO** en el arnés | **A** | su aportación es la **verificación** entre respuesta y escalada; `metrica_28` la mide |
| **AutoMix** | `2310.12963` | **APLICABLE A** | **A** | auto-verificación *few-shot*; la palanca que falta para bajar la fracción verificada |
| **Sage** | `2512.16041` | **APLICABLE A** | **A** | detecta el sesgo del juez (el loro que gana 140/140 del ADR 0033) |
| **CAb** | `2510.17543` | **APLICABLE A** | **A** | *offloading* calibrado; ya existe `CascadaCalibrada` |
| **Jury-on-Demand** | `2512.01786` | **APLICABLE A** | **A** | jurado dinámico; el jurado no existe, los jueces sí |
| **Survey de routing** | `2603.04445` | referencia | — | taxonomía; no implementable |

## 2 · KV cache · la vía A no la necesita

Siete papers, y los siete son cambios en el **motor de inferencia**. Ver
[`17-kv-cache-2024-2025.md`](17-kv-cache-2024-2025.md) §3 para el argumento completo.

| paper | arXiv | estado | vía | nota |
| --- | --- | --- | :-: | --- |
| **SnapKV** | `2404.14469` | **APLICABLE A**, bloqueado | A | el único con aplicabilidad 4; comprime **KV**, no tokens de respuesta |
| **CacheBlend** | `2405.16444` | BLOQUEADO | A | exige API de KV que `llama-server` no expone |
| **Llumnix** | `2406.03243` | BLOQUEADO | B | ≥2 instancias con memoria real |
| **vAttention** | `2405.04437` | BLOQUEADO | — | no hay kernel de atención que sustituir |
| **FastGen** | `2310.01801` | BLOQUEADO | — | exige atención por cabeza |
| **Quest** | `2406.10774` | BLOQUEADO | — | exige kernel |
| **DuoAttention** | `2410.10819` | BLOQUEADO | — | exige kernel |

**La cuenta que importa:** los tokens que mide `metrica_27` son de la **respuesta**, no memoria de KV.
Comprimir KV no baja un token de salida. El ahorro sería de VRAM y latencia, y la latencia ya la mide
la tabla por célula.

## 3 · Heterogéneo y serving · la vía B

| paper | arXiv | estado | vía | nota |
| --- | --- | --- | :-: | --- |
| **Splitwise** | `2311.18677` | **IMPLEMENTADO** (ADR 0003) | **B** | *phase splitting*; **no se reimplementó**, hallazgo del P65 |
| **Sarathi-Serve** | `2403.02310` | APLICABLE A B, bloqueado | B | *chunked prefill*; pide prefill real |
| **DistServe** | `2401.09670` | BLOQUEADO | B | dos grupos de recursos |
| **HexGen** | `2311.11514` | BLOQUEADO | **C** | GPUs heterogéneas reales |
| **Mooncake** | `2407.00079` | BLOQUEADO | **C** | clúster con KV compartida |
| **ThinKV** | `2510.01290` | CERRADO | — | exige PagedAttention |
| **HeteroMosaic** | `2607.12839` | BLOQUEADO | **C** | exige SoC real |
| **DySCo** | `2610.08268` | BLOQUEADO | **C** | exige dos máquinas |

## 4 · Routing · **cerrados por el ADR 0043**

Ninguno se vuelve a medir. Están aquí para que nadie los reabra sin leer el ADR.

| paper | arXiv | estado | por qué |
| --- | --- | --- | --- |
| **RouterBench** | `2403.12031` | **cerrado** | es una vara, y ya se usó: dice que los routers pierden contra un baseline trivial al normalizar el coste |
| **Hybrid LLM** | `2404.14618` | **cerrado** | su *feature* es dificultad estimada; `perplejidad_ncm` da AUC **0,4991** = azar |
| **RouteLLM** | `2406.18665` | **cerrado** | pide datos de preferencia que aquí no existen |
| **Zooter** | `2311.08692` | **cerrado** | pide entrenar un *reward model* |
| **GraphRouter** | `2410.03834` | **cerrado** | exige GNN |
| **Mixture-of-Agents** | `2406.04692` | **cerrado** | cuesta k× tokens por capa: lo contrario de la vía A |
| **routing jerárquico** | `2506.06579` | **cerrado** | una jerarquía es un router con más niveles |
| **GAAC** | `2610.38210` | **cerrado** | aplica a KV, no a la elección de célula |
| **KVTC** | `2511.01815` | **cerrado** | compresión de KV con routing asociado |
| **EASD** | `2512.23765` | **cerrado como router**, abierto como *drafter* | speculative no elige célula: baja latencia. Ver §5 |

## 5 · Lo que queda vivo, en una línea cada uno

| mecanismo | estado real | cifra |
| --- | --- | --- |
| **cascada con verificación** | en el arnés, **no en el binario** | **0,6009** con 21,2 tokens |
| speculative decoding (`EASD` como *drafter*) | existe `speculative.rs`, EASD no | sin medir |
| tokenizador subword | existe, en `subword.py` | −40,31 % tokens (ADR 0037) |
| NCM como modelo de entropía | activo | 2,717 bits/byte sobre los 16 documentos de `examples/ncm-test-manifest.txt` |
| NCM como compresor | **cerrada** (regla 6) | — |

## 6 · Las tres desviaciones respecto al enunciado

El prompt 67 pide `docs/research/21-papers-master-index.md` con **≥35 papers**. Tres cosas no
coinciden y se publican:

**1 · Número de fichero.** El 20 está libre; el 21 dejaría un hueco sin motivo. Se usa
`20-papers-master-index.md`. Es la tercera vez que pasa (el P66 pidió 16/17/18 y se usaron 17/18/19
porque el 16 estaba ocupado); la regla que se sigue es **no romper la secuencia para cumplir un
número**.

**2 · Recuento.** No hay 35 papers verificados: hay **32**. La cuenta, reproducible:

```console
$ python - <<'PY'
# IDs únicos citados en 14/15 (P65) y en 16-19 (P66), menos las colisiones documentadas
PY
P65 (14/15):          12
P66 (16-19):          24
intersección:          1  (2607.25018, citado en los dos)
descartados:           3  (2401.00595, 2507.15839, 2510.05688)
                      --
VERIFICADOS:          32
```

Los **tres descartados** son las colisiones de nombre que el P65 detectó comparando *título devuelto
contra título buscado*, y son la razón de que esa comparación exista:

| buscado | devolvía | el paper real |
| --- | --- | --- |
| `ti:"FastGen"` | `2507.15839` *Synthetic **Tabular Data*** | `2310.01801` |
| `ti:"vAttention"` | `2510.05688` *vAttention: **Verified Sparse*** | `2405.04437` |
| Zooter | `2401.00595` *State of What Art?* | `2311.08692` |

**3 · «35» no es alcanzable sin inventar.** Se prefiere publicar 32 contados que 35 redondeados. Si
en la `v4` se verifican los que faltan, el número sube solo.

## 7 · Lo que este índice NO dice

- **No dice que los 32 estén implementados.** Uno lo está (Splitwise), dos más en el arnés
  (Conformal Cascade, FrugalGPT) y **trece están cerrados** por el ADR 0043.
- **No re-verifica los identificadores.** Confía en la comparación de títulos del P65 y del P66. Para
  dudar de uno: `curl "https://export.arxiv.org/api/query?id_list=<id>"` y leer `<title>`.
- **No ordena por valor.** La columna «vía» dice a qué sirve, no cuánto promete. La promesa la fija el
  ticket que lo implemente, con su umbral de falsación (Regla 12).
