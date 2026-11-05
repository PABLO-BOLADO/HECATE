# ADR 0068 · Integridad de la métrica: cinco reglas que impiden repetir cuatro defectos

- **Estado:** aceptado
- **Fecha:** 2026-11-05
- **Extiende a:** [ADR 0040](0040-non-negotiable-rules.md) (once reglas) con las reglas **46–50**.
- **Origen:** cuatro defectos reales encontrados en el prompt 73, cada uno con su cifra.

## 1 · Por qué existen estas reglas

El prompt 73 encontró **cuatro defectos** en los instrumentos, y los cuatro tenían la misma forma: un
número plausible que **no medía lo que decía medir**. Ninguno se detectó leyendo el código; los cuatro
se detectaron porque el número no cuadraba con algo que ya se sabía.

Una regla escrita después del defecto no lo evita. Una regla **con su comprobación en la puerta** sí.

| defecto | cifra que lo delató | regla |
| --- | --- | --- |
| tres de cinco capas de latencia eran `resto / 3.0` | tres valores **idénticos** de 61,98 ms | **R49** |
| el arnés del motor comparaba contra una base tomada una sola vez | `kv_q8_0` pasó de **+42,1 % a −6,2 %** al intercalar | **R48** |
| faltaba calentamiento | `ttft` **386,6 → 211,7 ms** (×1,83) | **R47** |
| se seguía intentando un umbral que el rig no puede dar | `e2e_100` exigía 125 t/s y el rig da 10,7 | **R46** |
| la ronda anterior quedó al 70,6 % y la siguiente abrió 48 tickets | 25 sin cerrar, dos rondas seguidas | **R50** |

## 2 · Regla 46 · Un umbral imposible se renegocia con ADR, no se ignora

**Un umbral que no se cumple en dos rondas consecutivas con medición honesta se renegocia con ADR.**

La renegociación tiene tres partes, y las tres son obligatorias:

1. **Medir el techo estructural.** No es «lo que salió»: es «lo que se puede demostrar que el rig no
   da». `e2e_100 < 800 ms` exige 125 t/s; el rig decodifica a 10,7 t/s. **El rig no puede dar 125.**
2. **Documentar la causa con cifra.** No «no llegamos»: «el rig da X, el umbral exige Y, el cociente
   es Z, y ningún cambio de software multiplica Z por más de 2×».
3. **Fijar el nuevo umbral con justificación.** Del techo por un margen declarado, nunca de lo que
   salió en la mejor corrida.

**Comprobación:** `python scripts/check-rules.py --solo-umbral`. Falla si un umbral que lleva dos
rondas incumpliéndose no tiene su fila en el ADR de renegociación.

## 3 · Regla 47 · Calentamiento obligatorio: las tres primeras mediciones se descartan

**Toda medición de latencia, throughput o cualquier métrica de rendimiento descarta las tres primeras
observaciones.** Sin calentamiento, la primera medición paga la carga de los pesos desde disco (2 GB
en `qwen2.5-3b`), que no es latencia del sistema: es latencia del primer acceso.

**La evidencia:** `ttft` medido sin calentar, **386,6 ms**; con calentamiento, **211,7 ms**. Un factor
de **1,83×** en el número más importante de la ronda.

**Comprobación:** `python scripts/check-rules.py --solo-calentamiento`. Falla si un script de medición
no declara `--warmup` con un mínimo de 3, o si un JSON de medición no declara `calentado: true`.

## 4 · Regla 48 · A/B en el arnés, no solo en el protocolo

**Un arnés que compara N mejoras contra una base tomada UNA VEZ al principio viola la Regla 3.** Cada
mejora tiene su propio A/B: medir base, aplicar, medir, revertir si no mejora. Si la base cambia entre
la medición de una mejora y la de otra, **el orden de las corridas decide el resultado**.

**La evidencia:** el prompt 73 reportó «+80 %» en las últimas palancas de motor. Era el caché de
página. Al intercalar, `kv_q8_0` pasó de **+42,1 % a −6,2 %**: la «mejora estrella» era el orden.

**Comprobación:** `python scripts/check-rules.py --solo-intercalado`. Falla si un `examples/*-levers.json`
no declara `interleaved: true` o no guarda la base de cada palanca.

## 5 · Regla 49 · La métrica no inventa repartos

**`resto / N` está prohibido como métrica.** Si una capa no se puede medir por separado, se marca
`no_medido`. Si se puede, se mide con lo que el motor o el reloj exponen. **Nunca se estima dividiendo
el total entre las capas que faltan.**

**La evidencia:** tres de las cinco capas de latencia eran `resto / 3.0`. Tres números idénticos de
**61,98 ms** que nadie cuestionó, y un overhead de 187 ms que no cuadraba con ningún componente. Con
las capas medidas de verdad, el overhead es **45,7 ms** y su umbral se cumple.

**Comprobación:** `python scripts/check-rules.py --solo-imputado`. Falla si un `latency.json` tiene
`imputed: true` en cualquier capa, o si alguna capa no declara cómo se midió.

## 6 · Regla 50 · La ronda cierra al 85 % o no abre features nuevas

**Una ronda no abre features nuevas hasta que ≥85 % de los tickets de la ronda anterior estén
cerrados o falsados con ADR.** Los bloqueados por un ADR vigente no cuentan como deuda.

**La evidencia:** el prompt 73 cerró **60 de 85 (70,6 %)** y el prompt 74 llegó con 48 tickets nuevos.
El resultado es deuda de dos rondas atrás arrastrada, que es exactamente lo que esta regla impide.

**El cómputo, explícito:** deuda real = no empezados + falsaciones sin renegociar. Bloqueados por
ADR vigente **no** cuentan. Hoy: 60 cerrados, 13 no empezados, 5 falsaciones → **60 / 78 = 76,9 %**,
por debajo del 85 %. Por eso esta ronda **no abre features**: sus 48 tickets son renegociación, `E1`,
`ttft`, cascada, fiabilidad y cierre.

**Comprobación:** `python scripts/check-rules.py --solo-estabilizacion`. Falla si
`cerrados / (cerrados + deuda) < 0,85`.

## 7 · Lo que estas cinco reglas **no** hacen

- **No bajan ningún umbral por sí solas.** R46 exige medir el techo antes de proponer el número nuevo.
- **No sustituyen a las once del ADR 0040.** Se suman: siguen siendo 45 reglas heredadas más estas 5.
- **No son retroactivas.** No invalidan las mediciones del prompt 73; las explican. Los JSON de esa
  ronda se quedan como están, con el defecto documentado en su ADR.

## 8 · La comprobación conjunta

Las cinco viven en `scripts/check-rules.py` y son los pasos **31–35** de `verify.sh`. Un paso por
regla, con su control negativo: un `check` que no sabe fallar no comprueba nada, y ese fue el defecto
del `check-capacity-gate.py` del prompt 73, que buscaba una cifra literal y se quedó mudo cuando la
cifra cambió.
