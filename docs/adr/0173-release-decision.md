# ADR 0173 · Decisión de release de la ronda 89: `v4.3.7`, no `v4.4.0`

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R38, R87, R90, R103, R126, R133, R75

## La decisión

**`v4.3.7`.** No hay minor porque **R38 no se cumple y no se cumplía antes de empezar**.

| medición | valor |
| --- | ---: |
| capacidad al abrir la ronda | **68,92** |
| capacidad al cerrarla | **68,92** |
| **Δ de la ronda** | **0,00** |
| R38 (mínimo para minor) | **+2,00** |
| `check-capacity-delta` `delta_sistema` | **−2,72** · `cumple: false` |

**No es una ronda perdida: es una ronda que midió.** Lo que sigue es lo que se movió, lo que no, y por
qué el 0,00 es el resultado correcto y no un fracaso del trabajo.

## Lo que se movió, con su cifra

| concepto | antes | después | Δ | ¿mueve la capacidad? |
| --- | ---: | ---: | ---: | --- |
| **quinta capacidad del intersticio** | no existía | **existe y compone en 3/100** | — | **no**, y está medido por qué |
| ítem compuesto | 0,028689 | **0,032787** | +0,0041 | **≈ +0,025 puntos**, no publicados |
| pool: aciertos del mejor subconjunto | no medido | **63/140 con 2 células** | — | no |
| pool: aciertos con el pool completo | no medido | 60/140 | — | no |
| versatilidad (artefacto nuevo) | 0,0000 (2 categorías, nota del juez) | **0,2000** (5 categorías, aciertos) | **cambio de instrumento, no comparable** | no |
| coherencia | 0,375000 retirada | 0,03 con otro denominador | **no comparable** | **no vuelve** |
| Σ resoluciones | 1,7910 | **1,7910** | **0,00** | — |

## Lo que se falsó, y se publica como tal

| # | predicción | medido | veredicto |
| --- | --- | --- | --- |
| **P1** | verificación ≥ consenso + 0,05 en matemáticas | **18 vs 18, Δ 0** | **falsada** |
| **P2** | versatilidad 0,0000 → 0,5000 | **0,2 (1 de 5)** | **no cumplida** |
| **P3** | ítem 0,029 → ≥ 0,10 | **0,032787** | **no cumplida** |
| **P4** | el efecto en ≥2 de 4 bancos | **1 de 4** (0 de 4 con su propio test) | **falsada** |

**Cuatro de seis predicciones fallan y dos se cumplen** (P5 y P6, las de proceso, en
`prompt89-final.md`). Se publican las seis con su criterio, que es lo que R12 y R73 piden.

## Por qué `v4.3.7` y no `v4.4.0`

R38 pide **+2,00** de capacidad o no hay minor. La ronda movió **0,00**. La ruta C del ADR 0168
—versatilidad 0,5 + capacidad 7/8 + una tarea de cobertura— se calculó en **+1,7910** **antes de
medir**, y la fase 4 la dejó peor: el ítem confirmó **1 de 4** y no se movió.

**Cambiar el umbral para que quepa sería el defecto que R46 prohíbe sin ADR de renegociación**, y no
hay causa estructural nueva que lo justifique: la causa es que el pool no da para más y está medido.

## Lo que la ronda **sí** dejó, y es lo que se lleva la 90

1. **La quinta capacidad existe** y está bajo control: 0 lecturas de la referencia, `celulas_usadas ==
   1` nunca compone, 3 tareas componen y **las 3 son correctas**.
2. **El cuello está nombrado con su tabla** (R134): cuatro de seis células arrastran, y el pool de 2
   rinde más que el de 6.
3. **El límite está localizado**: en **97 de 100** tareas no hay una segunda célula que afirme un valor
   comparable. Eso no se arregla con otro método; se arregla con otro **pool**.
4. **La puerta dejó de callarse**: `set +e` no desactiva el `trap ERR`, y eso costó tres corridas de 16
   a 27 minutos. Está arreglado y probado a la inversa.
5. **La condición imposible está publicada** como errata (ADR 0165) y confirmada con medición (ADR
   0172).

## Lo que no se toca

- **R38 sigue en +2,00.** No se mueve.
- **El criterio de ganancia por categoría sigue en ≥3 con ≥+6** (R115). Hoy **1 de 3**.
- **κ ≥ 0,40 sigue sin medirse**: las 21 etiquetas humanas siguen vacías (R125).
- **La coherencia sigue fuera de la fórmula** (R121): su artefacto nuevo cambia de denominador y **no
  se compara** con el retirado.
- **No se reescribe ningún documento fechado.** Los de la ronda 88 siguen como están; los nuevos van
  al lado.

## El tag

`v4.3.7`, sobre el commit que pase la puerta completa en árbol limpio (R2, R110), con
`scripts/tag-release.sh`. **No se etiqueta sin volver a pasar la puerta**: la `v3.9.0-rc1` se etiquetó
sin hacerlo y dejó cuatro tests rojos en `main`.
