# Capacidad con las dos cifras · ronda 84

- **Ticket**: T58 del prompt 84
- **Reglas**: R38, R90, R103
- **ADR**: [`0135-capacity-delta-v84.md`](../adr/0135-capacity-at-open-and-close.md) (R103)

## 1 · Las dos cifras, y por qué son dos

**R103 obliga a publicar dos y a no sustituir una por la otra.**

| cifra | valor | contra qué | qué responde |
| --- | ---: | --- | --- |
| **capacidad absoluta** | **70,38 %** | `v4.3.0` (la vara vigente) | ¿dónde está el sistema? |
| **delta de la ronda** | **0,00** | el estado al abrir la ronda 84 | ¿ha servido esta ronda? |

**Las dos son iguales porque la ronda no ha movido la fórmula de capacidad.** Ha movido instrumentos,
ha medido, y ha declarado una palanca que **no se ha implementado**.

## 2 · La comparación con las dos varas, y cuál es válida

| comparación | delta | ¿válida? | por qué |
| --- | ---: | --- | --- |
| contra `v4.3.0` | **−4,03** | **sí** | es el release donde cambió el instrumento (R90) |
| contra `v4.3.1` | **0,00** | **sí**, para el delta de la ronda | misma fórmula, mismo sistema |
| contra `v4.1.0` | no comparable | **no** | 21 ítems frente a 25: otra vara |
| contra `v4.2.1` (+2,76) | no comparable | **no** | otro sistema y otra fórmula |

## 3 · Por qué el delta es cero, y no es una decepción

**Ninguna de las cinco palancas de la ronda mueve la capacidad, y se sabía antes de medir:**

| palanca | efecto esperado (declarado antes) | efecto medido |
| --- | --- | --- |
| verificación por tipo | **0** — el juez ya verifica el 100 % | 0 |
| ponderación por confianza | **±1 tarea** | 0 (las tres franjas no se mueven) |
| banco de composición | **0** — el consenso no llega a las difíciles | 0 (29,3 %, sin cambio) |
| refutación explícita | no medida | no implementada |
| **síntesis de fragmentos** | **el único que puede moverla** | **no implementada**, `propuesta_con_ADR` |

**Un delta de cero publicado es información**: dice que la ronda corrigió la comprensión del problema y
no añadió capacidad. Esconderlo habría sido peor.

## 4 · El delta que sí se ha movido: la coherencia

**La capacidad no se mueve, pero un eje sí**, y no entra en la fórmula porque su peso ya está
contabilizado con el valor anterior:

| eje | `v4.3.2` | ronda 84 | delta |
| --- | ---: | ---: | ---: |
| capacidad | 0,4444 / 0,5714 | 0,4444 / 0,5714 | **0,0000** |
| cobertura/coste | 0,4205 / 0,5207 | 0,4205 / 0,5207 | **0,0000** |
| coherencia | 0,5500 / 0,4389 | 0,5500 / 0,4389 | **0,0000** |
| versatilidad | 0,0000 / 0,0000 | 0,0000 / 0,0000 | **0,0000** |

**Los cuatro ejes están donde estaban.** Lo que la ronda 84 añade es **saber por qué**, con una
desagregación por dificultad y por categoría que antes no existía.

## 5 · El veredicto de R38 y de R90

| regla | umbral | medido | ¿cumple? |
| --- | --- | ---: | --- |
| **R38** | ≥ +2,00 | **−4,03** contra `v4.3.0` | **no** |
| **R90** | instrumento declarado | contra `v4.3.0`, sin cambio de fórmula | **sí** |
| **R103** | dos cifras publicadas | 70,38 % absoluta y Δ 0,00 | **sí** |

**R38 no cumple y el release es un `.3`.** No se estira el número.

## 6 · Lo que este documento no permite

- **No permite comparar `70,38 %` con `73,16 %`** de `v4.1.0`: son fórmulas de 25 y 21 ítems.
- **No permite presentar el Δ 0,00 como si fuera la capacidad absoluta**, ni al revés.
- **No permite declarar la ronda «sin efecto»**: el efecto está en la comprensión, y se mide por el
  número de palancas descartadas con cifra (tres de cinco).
