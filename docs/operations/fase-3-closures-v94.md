# Cierre de la fase 3 · ronda 94 · H2

- **Ronda:** 94 · **Fase:** 3 · **Tickets:** T15–T22
- **Presupuesto:** **0 generaciones**. La fase arregla un instrumento y mide su efecto sobre artefactos que ya existen.
- **Reglas:** R11, R136, R142, R153, R158, R160 · **ADR:** [0205](../adr/0205-funcion-sin-argumentos.md)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T15** | cerrado | [prompt94-baseline.md](prompt94-baseline.md) | H2 **confirmado**: dos pares de argumentos, **el mismo `17.2919`** |
| **T16** | cerrado | `tests/python/test_compute_capacity_throughput.py` | **4 tests en rojo** escritos antes del arreglo |
| **T17** | cerrado | `scripts/compute-capacity.py` | la función convierte; la capacidad pasa a **69,00** (**−0,07**) |
| **T18** | cerrado | `scripts/check-rules.py` | **R160** con paso en la puerta: **110** reglas, `139` pasos |
| **T19** | cerrado | [fase-3-closures-v94.md](fase-3-closures-v94.md) | **`EXIT=1`** con el test incompleto: el control sabe fallar |
| **T20** | cerrado | [throughput-v94.json](../../examples/throughput-v94.json) | **tres** lecturas con `n`, ronda, modelo y comparabilidad |
| **T21** | cerrado | [0205-funcion-sin-argumentos.md](../adr/0205-funcion-sin-argumentos.md) | el ADR, con la conclusión de la ronda 93 reabierta |
| **T22** | cerrado | [throughput-v92.json](../../examples/throughput-v92.json) | `superado_por`, y la fórmula **no lo abre** |

## 2 · T15 · H2, medido y no leído

```text
T(0.5534; 28.60) = 17.2919
T(0.9;    40.0)  = 17.2919
iguales? True  ->  H2 CONFIRMADO
```

**Dos pares de argumentos distintos, dos salidas idénticas.** El `0,432297` que la ronda 93 publicó
como «la unidad corregida» no era el cociente de sus argumentos: era el campo
`throughput_agregado_t_s` del artefacto de la **ronda 92**.

## 3 · T16 y T17 · El test primero, y el arreglo en la dirección incómoda

**Los cuatro tests se escribieron antes del arreglo y se vieron rojos:**

```text
FAILED test_dos_entradas_distintas_dan_salidas_distintas
FAILED test_un_tokens_por_tarea_no_positivo_devuelve_cero
FAILED test_el_artefacto_se_usa_solo_si_es_de_la_ronda_vigente
FAILED test_la_funcion_declara_su_fuente
4 failed in 0.37s
```

El arreglo **separa dos responsabilidades** que estaban mezcladas:

| función | qué hace |
| --- | --- |
| `throughput_en_tokens_por_segundo(tareas_por_s, tokens_por_tarea)` | **convierte**, y nada más |
| `_artefacto_de_throughput()` | devuelve el fichero **solo si es de `RONDA_ACTUAL`** |
| `ronda_del_artefacto_de_throughput()` | dice de qué ronda es el que hay, sea o no el vigente |
| `fuente_del_throughput()` | publica de dónde salió el número (R136) |

**El efecto sobre la cifra, y es una bajada:**

| | tokens/s | estado |
| --- | ---: | ---: |
| lo que la fórmula cobraba | 17,2919 | 0,432297 |
| la conversión honesta | **15,8272** | **0,395681** |
| **Δ** | | **−0,07 puntos** |

**Capacidad: 69,07 → 69,00.** La ronda 93 se había regalado una décima leyendo un artefacto caducado.
Se publica la bajada antes de buscar la palanca que la suba (R11): una ronda que arregla un
instrumento y publica una **subida** no ha arreglado nada, ha cambiado la regla de medida a su favor.

## 4 · T20 · Las tres lecturas, y cuál es la vigente

| lectura | tokens/s | estado | n | ronda | modelo declarado |
| --- | ---: | ---: | ---: | ---: | --- |
| `constante_v92` | 17,2919 | 0,432297 | 20 | 92 | `qwen2.5-coder-1.5b-instruct-q4_k_m.gguf` |
| **`conversion_v92` (vigente)** | **15,8272** | **0,395681** | **140** | 92 | igual |
| `medicion_v93` | 44,7366 | **1,000000** | **35** | 93 | **no lo declara** |

**El criterio de la elección se escribe antes de mirar cuál es la cómoda:** la vigente es la única
lectura que usa **el mismo banco (140 tareas)** que el resto de los ítems del contrato. Las otras dos
incumplen una condición cada una.

**Y la tercera lectura, que vale +1,2086, NO se cobra.** Dos motivos, los dos con cifra:

1. **n = 35, no 140.** Es un subconjunto de 2 categorías de 7. Cobrarlo sería hacer con el
   `throughput` exactamente lo que H1 denuncia con la nota.
2. **El artefacto v93 no declara el modelo** y el v92 sí. R142 exige que el instrumento se parezca al
   producto: sin modelo declarado **no se puede afirmar que sea el mismo sistema**. Lo avisaba el §8
   del prompt 94 y se comprobó antes de comparar nada.

## 5 · T18 y T19 · R160, con dientes

La comprobación exige que **cada una de las tres** funciones de conversión aparezca al menos **dos
veces** en el test —una por entrada—, de modo que quitar el test deje la regla roja.

```text
# en verde
. 3 funciones de conversion con test de dos entradas

# y en rojo, con una función sin cubrir (EXIT=1)
x regla 160: una funcion de conversion no tiene test de dos entradas
    `estado_por_meta_inversa` aparece 0 vez/veces en el test y hacen falta >= 2 entradas
```

**Un matiz que se aprendió midiendo:** con el fichero de test **ausente**, la regla devuelve «hueco
declarado» y **pasa en verde** — es el patrón `regla_con_hueco` del repositorio, donde un artefacto
que falta se avisa pero no tumba la puerta. **El rojo real es el test presente e incompleto**, y es el
que se construyó para T19.

## 6 · La puerta, con los cuatro números

| | antes (v4.3.11) | ahora |
| --- | ---: | ---: |
| pasos | 137 | **139** |
| sin Rust | 132 | **134** |
| sin Python | 130 | **132** |
| sin ninguno (**derivado**) | 125 | **127** |

`139 − 5 − 7 = 127`. **El cuarto se deriva, no se escribe**, porque escrito a mano se quedó corto en
las cuatro rondas anteriores.

**Y las reglas que la puerta ejecuta pasan de 70 a 110**, porque se arregló el contador de
`todas-las-reglas-v93.py` en la fase 2: leía solo las banderas literales y dejaba fuera las **40** que
van por `regla_con_hueco`.

## 7 · Lo que la fase 3 deja escrito

1. **Una función que no usa sus argumentos no es un instrumento.** Y el test que la cubría comprobaba
   el valor, no la dependencia: un test puede pasar durante años sobre una función decorativa.
2. **Arreglar un instrumento puede bajar la cifra, y eso es la prueba de que el arreglo era real.**
   Aquí bajó 0,07 y se publicó antes de buscar nada que la subiera.
3. **La palanca de +1,2086 existe, está medida y no se cobra**, porque su banco es un subconjunto y su
   modelo no está declarado. La fase 4 tiene la condición escrita: 140 tareas, contrato v94, modelo
   declarado.
