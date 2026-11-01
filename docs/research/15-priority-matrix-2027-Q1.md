# Matriz de prioridad 2027-Q1 · qué se implementa y qué no

> Ticket 6 del prompt 64. Aplica un criterio explícito a los papers del
> [informe 14](14-deep-research-2027-Q1.md) y decide qué entra en Fase 1–3.
>
> **Punto de partida honesto: son 12 papers verificados, no 19.** Siete de los que el prompt proponía
> no tienen identificador comprobable y quedan fuera por la regla 12, sin más discusión.

---

## 1 · El criterio

```text
puntuación = (Ganancia × Novedad) / (Coste × Riesgo)
```

| variable | 1 | 3 | 5 |
| --- | --- | --- | --- |
| **Ganancia** | no toca ninguna métrica del repo | puede mover una de las cuatro | mueve el score del organismo |
| **Novedad** | ya está implementado | es una variante de algo que hay | no existe nada parecido |
| **Coste** | S: un fichero y un test | M: un módulo y una medición | L: kernel, hardware o semanas |
| **Riesgo** | el paper y el régimen coinciden | hay una diferencia declarada | el paper no valida en nuestro régimen |

El **Riesgo** no mide dificultad: mide si el paper se validó en el régimen donde se quiere usar. Un
paper difícil aplicado a su propio régimen es riesgo 2; uno fácil aplicado a otro régimen es riesgo 4.

## 2 · La tabla completa

| # | paper | G | N | C | R | **puntos** | ¿aplicable aquí? |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | `2512.16041` Sage | 4 | 5 | 1 | 2 | **10,00** | sí |
| 2 | `2603.04445` survey de routing | 3 | 3 | 1 | 1 | **9,00** | sí |
| 3 | `2610.38210` GAAC | 5 | 5 | 3 | 2 | **4,17** | sí |
| 4 | `2512.01786` Jury-on-Demand | 5 | 4 | 3 | 2 | **3,33** | sí |
| 5 | `2506.06579` routing jerárquico | 3 | 2 | 1 | 2 | **3,00** | sí |
| 6 | `2512.23765` EASD | 4 | 4 | 3 | 3 | **1,78** | sí |
| 7 | `2607.25018` Conformal Cascade | 4 | 4 | 3 | 4 | **1,33** | sí, con clustering |
| 8 | `2510.17543` CAb | 3 | 3 | 3 | 3 | **1,00** | sí |
| 9 | `2511.01815` KVTC | 3 | 3 | 5 | 3 | **0,60** | sí, opt-in |
| 10 | `2510.01290` ThinKV | 2 | 4 | 5 | 4 | **0,40** | **no**: exige kernel PagedAttention |
| 11 | `2607.12839` HeteroMosaic | 2 | 4 | 5 | 5 | **0,32** | **no**: exige SoC real |
| 12 | `2610.08268` DySCo | 2 | 4 | 5 | 5 | **0,32** | **no**: exige dos máquinas |

### El criterio de detención del prompt NO se dispara

El prompt decía: «si menos de 5 papers tienen ganancia ≥3, el prompt se replantea». Medido:

```text
papers con Ganancia ≥ 3 : 9 de 12
```

Nueve. El replanteamiento no procede. Lo que sí procede es la corrección del censo: 12 verificados,
no 19, y de esos 12 **tres no son aplicables a esta máquina por motivo técnico escrito**.

## 3 · Los que se implementan, y en qué orden

Los ocho primeros por puntuación, con el destino y el test de activación ya decididos. La columna
«ya existe» es la que evita repetir el prompt 61: si el código está, el ticket es de conexión, no de
implementación.

| orden | híbrido | fichero de destino | ¿ya existe? | test de activación |
| ---: | --- | --- | --- | --- |
| 1 | **Sage sobre el juez** | `tests/python/test_judge_sage.py` | no | Sage detecta el sesgo del `MockEvaluator` que el ADR 0033 midió (loro gana 140/140) |
| 2 | **features de dificultad** | `crates/core/mesh-router/src/expert_profile.rs` | perfil sí, dificultad no | `metrica_23` con la feature nueva muestra Δ ≠ 0 |
| 3 | **GAAC en el sidecar KV** | `python/hecate/kv/gaac.py` | no | perplejidad idéntica y KV −25 % |
| 4 | **jurado dinámico** | `crates/core/mesh-quality/src/` | jueces sí, jurado no | sesgo del jurado < 50 % del mejor juez individual |
| 5 | **jerarquía explícita** | `repartir_en_cascada` | la función sí, la jerarquía no | tokens −20 % con score igual |
| 6 | **EASD** | `crates/core/mesh-orchestrator/src/speculative.rs` | SD sí, EASD no | score +1 punto sobre SD estándar |
| 7 | **Conformal Cascade conectado** | `repartir_en_cascada` | **sí, entero** | escaladas −25 % con accuracy −1 punto máximo |
| 8 | **CAb** | `repartir_en_cascada` | **sí** (`CascadaCalibrada`) | offloading −30 %, cobertura ≥95 % |

Los cuatro restantes (KVTC, ThinKV, HeteroMosaic, DySCo) quedan **documentados y no implementados**,
con el motivo escrito en el informe 14. Implementarlos sin poder medirlos sería añadir superficie de
fallo para producir una cifra que nadie puede comprobar.

## 4 · Lo que la matriz dice y no dice

**No dice que estos ocho vayan a mover la barra.** Dice que son los que tienen mejor relación entre
lo que prometen y lo que cuesta comprobarlo. El margen real disponible es **+0,0509**, no +0,1513, y
ocho tickets no cambian esa aritmética: la cambia que alguno capture una parte.

**No dice que la tesis se vaya a demostrar.** El techo del que habla `metrica_23` no es de
algoritmo, es de dato: cuatro constantes por célula medidas con cinco sondas. Ningún paper de esta
ronda aporta más sondas por célula. Si los ocho tickets se implementan y la especialización sigue en
+0,00 %, la conclusión no será que los papers eran malos: será que el cuello de botella estaba donde
el ADR 0035 dijo que estaba.

**Y una cosa que sí dice, incómoda:** dos de los ocho (Conformal Cascade y CAb) están implementados
desde la `v3.6.2` y nunca se conectaron. Antes de traer ocho papers nuevos, la pregunta honesta es
cuántas de las nueve «capacidades validadas sin activar» del prompt 64 siguen ahí por el mismo
motivo.

```text
verificadas en el repositorio:  ODAR (3 ficheros) · cascadas conformales (1 módulo, 27 KB)
localizadas con los nombres del prompt:  1 de 9
```

Ocho de las nueve no aparecen con el nombre que el prompt les da. Eso no significa que no existan —
`isoton` aparece en cuatro ficheros— pero significa que **el inventario del prompt no es fiable**, y
el ticket 26 («activar las 9 capacidades») no se puede ejecutar contra una lista que no se puede
localizar. Se sustituye por un inventario medido antes de tocarlo.
