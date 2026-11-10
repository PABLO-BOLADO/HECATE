# Acta de la fase 5 · re-derivar los ítems que dependen del pool (T51–T58)

- **Ronda**: 90
- **Fase**: 5 de 8
- **Tickets**: 8 (T51–T58), todos `cerrado`
- **Estimado**: 6,5 h · **Real**: 2,5 h
- **Generaciones nuevas**: **0** (R124). Todo sale de `emergence-raw-v2.json` y del banco ciego.

## Lo que se hizo

Re-derivar los tres ítems que podían depender del tamaño de la consulta —`cobertura_coste`,
`calidad_del_banco` y `capacidad_solo_tejido`— midiendo **a cuatro tamaños** (`k = 1, 2, 3, 6`) en vez
de sólo al que se adopta, para que la curva se vea.

## Los artefactos

| ticket | estado | artefacto | qué es |
| --- | --- | --- | --- |
| **T51** · el banco de cobertura | `cerrado` | [`banco-cobertura-v90.md`](banco-cobertura-v90.md) | el banco ciego, la fórmula y **la curva monótona**: el eje prefiere `k = 1` |
| **T52** · el numerador | `cerrado` | [`numerador-cobertura-v90.md`](numerador-cobertura-v90.md) | `sintesis_por_tipo`; resueltas idénticas en `k = 2` y `k = 3` (43) |
| **T53** · el router, re-medido | `cerrado` | [`router-remido-v90.md`](router-remido-v90.md) | **el 13,0678 no reproducía**: el bueno es 13,3790, y bajaba la cifra |
| **T54** · contraste de P5 | `cerrado` | [`contraste-p5-v90.md`](contraste-p5-v90.md) | **P5 se cumple**: 0,6714 frente a ≥ 0,55 |
| **T55** · `calidad_del_banco` | `cerrado` | [`calidad-del-banco-v90.md`](calidad-del-banco-v90.md) | **no se mueve**: el ítem no incorpora política de consulta |
| **T56** · `capacidad_solo_tejido` | `cerrado` | [`capacidad-solo-tejido-v90.md`](capacidad-solo-tejido-v90.md) | **el pool no lo mueve**, y aparece una inconsistencia que **no se cobra** |
| **T57** · el eje re-derivado | `cerrado` | [`eje-cobertura-v90.json`](../../examples/eje-cobertura-v90.json) | estado **0,671403**, cuatro tamaños y control negativo propio |
| **T58** · consolidar | `cerrado` | [`fase-5-closures-v90.md`](fase-5-closures-v90.md) | este acta |

## Los resultados que deciden

| magnitud | valor | resolución | ¿se mueve? |
| --- | ---: | --- | --- |
| `cobertura_coste` | 0,441031 → **0,671403** | 1 tarea / 1 token | **sí**, +0,230372 |
| `calidad_del_banco` | 0,5265 → 0,5265 | — | **no** (invariante) |
| `capacidad_solo_tejido` | 0,375 → 0,375 | 1/8 = 0,125 | **no** (el pool no la mueve) |
| Δ de capacidad de la fase | | | **+0,9215 puntos** |

## Las dos correcciones que **bajan** la cifra, y por eso se aplican

**El denominador no reproducía.** La fórmula leía `router: 13,0678`, que viene de la ronda 82.
Re-medido sobre el volcado da **13,3790**, y ese valor ya estaba escrito en `ejes-ciegos-v87.json`
desde la ronda 87. Con el que reproduce el estado es 0,6714 en vez de 0,6874: **−0,0160**.

**La curva completa.** Medir sólo `k = 2` y `k = 3` habría escondido que el máximo del eje está en
`k = 1` (**0,8605**). Publicarlo no mejora la cifra: la relativiza.

Las dos van contra el número publicado. Es lo que las hace defendibles.

## Lo que la fase encuentra y **no** cobra

**El eje de capacidad nunca se re-derivó después de R113.** `ejes-ciegos-v87.json` midió el tejido con
`seleccion` (41 resueltas). Con `sintesis_por_tipo` —el método que R113 recableó en la ronda 86— son
**43**, y el eje pasaría de **0,375 a 0,500**: +0,750 puntos.

**No se adopta**, por tres razones que se sostienen juntas:

1. el delta es **exactamente un paso** de la resolución (1/8 = 0,125);
2. la evidencia **empeora** al subir la cifra: `p` pasa de **0,7266 a 1,000000**;
3. es un cambio de **método de composición**, y R106 exige una ablación que no se ha corrido.

**Un número que sube mientras su evidencia desaparece no es una mejora.** El estado se queda en
0,375 y la inconsistencia queda documentada con las dos cifras al lado, para que la ronda siguiente la
pueda cobrar con su ADR y su ablación.

## Lo que la fase confirma

**`calidad_del_banco` es invariante al tamaño de la consulta.** Su valor es el mismo con `k = 1`,
`k = 2` y `k = 6`, porque mide las 840 respuestas del banco y no una composición. Queda declarado como
**invariante**: si alguien cambia `k` y ese ítem se mueve, hay un defecto en el ítem.

**El pool de 2 no mueve `capacidad_solo_tejido`.** `k = 2` y `k = 3` dan 0,500 los dos: la tercera
célula no cambia quién gana en ninguna de las 80 tareas de ese banco.

## El balance de la ronda, tras cinco fases

| fase | Δ aplicado | Δ medido y no aplicado |
| --- | ---: | ---: |
| 1–3 | 0,00 | −3,02 |
| 4 | 0,00 | — |
| 5 | **+0,92** | — |
| **balance** | **+0,92** sobre 68,92 | −3,02 |

Queda **+0,92**, no −2,10. Las fases 1–3 **midieron** que tres ítems valen 3,02 puntos menos de lo que
la fórmula dice y **no los cobraron**; cobrarlos es `V90-1`. Para llegar a R38 (+2,00) con la cifra que
lee el operador haría falta **+1,08** en las fases 6–7. El único ítem con ese margen es
`tareas_compuestas_resueltas` (**+3,88** de margen, condición 0,029 → 0,53), y por sí solo no llega
—además de que su coste son **generaciones**, fuera del presupuesto declarado.

**Si las fases 6–7 no lo consiguen, se escribe el ADR de techo estructural (R46) y R38 no se mueve.**

## Lo que la fase NO consigue

- **No corrige el ítem `cobertura_coste`.** Su curva es monótona en `k`: cuanto menos se consulta,
  mejor puntúa. Corregirlo exige reabrir ADR 0118.
- **No cobra la inconsistencia de `capacidad_solo_tejido`.** Documentada, no cobrada.
- **No re-mide el banco de calidad.** Eso costaría 840 generaciones y no está en el presupuesto.

## Verificación

```
python scripts/check-fase.py 5              -> 8/8 tickets con su artefacto
python scripts/check-constancia.py --orden  -> constancia en verde
python scripts/check-rules.py               -> las 12 comprobaciones en verde
bash scripts/preflight.sh                   -> en verde
bash scripts/verify.sh                      -> los 120 pasos en verde
```

## Reproducir la fase entera

```bash
.venv/Scripts/python.exe scripts/build-eje-cobertura-v90.py   # T51, T52, T53, T54, T57
.venv/Scripts/python.exe scripts/build-eje-capacidad-v90.py   # T56 (y el router de T53)
```

Cero generaciones: los dos leen el volcado y el banco ciego.
