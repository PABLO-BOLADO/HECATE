# Fase 5 — Recompose con material ciego: ninguna formulación gana

- **Fecha:** 2026-11-06
- **Fase:** 5 (T43–T52)
- **Reglas:** R3, R48, R69 · [ADR 0106](../adr/0106-formulacion-cierre.md)

## 1 · Los diez tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T43** P2 en ciego 1 | `falsado` | [`ciego-1-p2-v79.md`](../benchmarks/ciego-1-p2-v79.md) | score **0,3985** < P1 0,4658 |
| **T44** P2 en ciego 2 | `falsado` | [`ciego-2-p2-v79.md`](../benchmarks/ciego-2-p2-v79.md) | score **0,3523** < P1 0,3929 |
| **T45** P3 en ciego 1 | `cerrado` | [`ciego-1-p3-v79.md`](../benchmarks/ciego-1-p3-v79.md) | +0,0012 · `p = 0,125` |
| **T46** P3 en ciego 2 | `cerrado` | [`ciego-2-p3-v79.md`](../benchmarks/ciego-2-p3-v79.md) | +0,0052 · `p = 0,500` |
| **T47** P4 en ciego 1 | `falsado` | [`ciego-1-p4-v79.md`](../benchmarks/ciego-1-p4-v79.md) | idéntico a P2 |
| **T48** P4 en ciego 2 | `falsado` | [`ciego-2-p4-v79.md`](../benchmarks/ciego-2-p4-v79.md) | idéntico a P2 |
| **T49** A/B de las cuatro | `cerrado` | [`ab-formulaciones-v79.md`](../benchmarks/ab-formulaciones-v79.md) | orden estable, Δ < 0,006 |
| **T50** ¿gana alguna? | `falsado` | [`formulacion-adoptada-v79.md`](../benchmarks/formulacion-adoptada-v79.md) | **ninguna** |
| **T51** ADR de cierre | `cerrado` | [`0106-formulacion-cierre.md`](../adr/0106-formulacion-cierre.md) | aceptado |
| **T52** consolidación | `cerrado` | este documento | — |

**0 tickets en estado prohibido.**

## 2 · La tabla que resume la fase

| formulación | Δ ciego 1 | Δ ciego 2 | `p` ciego 1 | `p` ciego 2 | veredicto |
| --- | ---: | ---: | ---: | ---: | --- |
| P1 | — | — | 0,125 | 0,500 | **adoptada por descarte** |
| P2 | **−0,0673** | **−0,0406** | 1,000 | 0,500 | falsada |
| P3 | +0,0012 | +0,0052 | 0,125 | 0,500 | no utilizable |
| P4 | **−0,0673** | **−0,0406** | 1,000 | 1,000 | falsada (= P2) |

## 3 · Los dos hallazgos sólidos de la fase

**Primero: el orden de las formulaciones es idéntico en los dos bancos** (P3 > P1 > P2 = P4). Eso
descarta que la comparación sea ruido, y es la única cosa que el A/B demuestra con firmeza.

**Segundo: componer por paso es peor que concatenar, y se repite.** Ya se había medido en la ronda 78
sobre las 61 tareas del banco ampliado (−0,0529); ahora se repite en dos bancos ciegos (−0,0673 y
−0,0406). **Tres mediciones independientes en la misma dirección.**

## 4 · Lo que la fase NO entrega y por qué no se finge

- **No hay formulación adoptada que mejore.** Se adopta P1 por descarte, y se escribe así.
- **P4 no es una cuarta formulación.** Delega en P2 y da resultados idénticos bit a bit. Se retira del
  arnés como formulación independiente (ADR 0106 §6).
- **No se mide `score(P2) > score(P1) + 0,03` en ningún banco.** El criterio se fija en R69 antes de
  medir y el resultado es negativo dos veces.

## 5 · Coste declarado (R55)

| ticket | estimado | real |
| --- | ---: | ---: |
| T43–T48 (seis mediciones) | 3 h | 1,5 h |
| T49–T50 (A/B y decisión) | 2 h | 1,5 h |
| T51 (ADR) | 2 h | 1,5 h |
| T52 (consolidación) | 1 h | 1 h |
| **total** | **8 h** | **5,5 h** |

Desvío −31 %: las ocho evaluaciones se ejecutan en menos de un minuto cada una porque el volcado de
respuestas ya estaba medido. **El coste de esta fase lo pagó la Fase 2**, que es donde se midieron las
294 inferencias por banco.
