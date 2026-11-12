# Manifestación de los cuatro ejes · ronda 92

> **T69 · T70** · R78 (cuatro ejes) · R92 (control negativo) · R121 (el peso no se redistribuye) ·
> R126 (resolución declarada) · R123 (un concepto, una cifra)

## 1 · Los cuatro ejes, con la cifra viva

Leídos de `compute-capacity.py --json`, no de memoria:

| eje | artefacto | estado | peso | aporta | ¿entra? | control negativo |
| --- | --- | ---: | ---: | ---: | :---: | --- |
| capacidad | `examples/eje-capacidad-v87.json` | **0,375000** | 0,06 | 2,2500 | **sí** | `efecto real` (0,375 → 0,000 al barajar) |
| cobertura/coste | `examples/eje-cobertura-v91.json` | 0,671403 | 0,04 | **0,0000** | **no** (R144) | `efecto real` (0,671 → 0,000) |
| coherencia | `examples/eje-coherencia-v87.json` | 0,375000 | 0,03 | **0,0000** | **no** (R121) | `efecto real (negativo)` (−0,1458 al barajar uso) |
| versatilidad | `examples/eje-versatilidad-v87.json` | **0,000000** | 0,02 | **0,0000** | sí | — |

**Suman 2,25 de los 68,23.** Dos de los cuatro están fuera de la fórmula y el peso **no se
redistribuye** (R121).

## 2 · El contrato nuevo no mueve los ejes, y se dice por qué

Los cuatro ejes no miden la longitud de la respuesta: miden **el tejido contra una célula sola**
(capacidad), **el coste por tarea resuelta** (cobertura), **el aprovechamiento de las consultadas**
(coherencia) y **las categorías ganadas componiendo** (versatilidad). Sus bancos están **sellados**
(`ciego-1-v82`, el banco de la ronda 89) y son **independientes del banco canónico** de la fase 7.

Por eso el contrato de generación de la fase 7 **no los re-mide**: no hay ninguna cifra de los ejes
que se calcule sobre las 140 tareas del banco canónico. **No se presentan como medidos con el
contrato nuevo**: se presentan como lo que son, mediciones de sus propios bancos, con su fecha.

## 3 · T70 · El control negativo, no rehecho, y por qué

R92 exige que cada eje se caiga cuando se baraja su señal. Los cuatro controles **existen y están
publicados en sus artefactos**:

| eje | señal real | con la señal barajada | caída |
| --- | ---: | ---: | ---: |
| capacidad | 0,375000 | 0,000000 | **−0,375000** |
| cobertura | 0,671403 | 0,000000 | **−0,671403** |
| coherencia | 0,375000 | 0,520833 | **+0,145833** (control **negativo**: la señal invertida lo empeora) |
| versatilidad | 0,000000 | — | no hay señal que barajar |

**No se rehacen**, y el motivo está escrito: R14 prohíbe re-medir una medición sin reabrir su ADR, y
estos controles no han cambiado porque **su banco no ha cambiado**. Rehacerlos gastaría generaciones
para reproducir un número que ya está en el árbol con su sello.

**El de versatilidad no tiene control porque vale cero**: no se puede caer una señal que no existe.
Se declara el hueco en vez de rellenarlo.

## 4 · Hallazgo · `versatilidad` tiene tres artefactos y ninguno se declara superado

`eje-versatilidad-v87.json` (0,0000) · `v88` (0,0000) · `v89` (**0,2000**). **Ninguno lleva
`superado_por`**, y la fórmula lee **v87**.

Es una violación de R123 —un concepto, una cifra— y se resuelve **sin subir la cifra**:

- **La cifra canónica es 0,0000** (v87), que es la que la fórmula calcula.
- **v89 no se adopta**, y el motivo es la lección que el propio repositorio tiene escrita: *un número
  que sube al cambiar de banco no es un número que sube*. La ronda 89 pasó de 0,0000 a 0,2000
  cambiando el banco, y ese paso no describe una mejora del tejido.
- **El precio de adoptarlo está declarado**: `0,20 × 0,02 × 100 =` **+0,40 puntos**, que llevaría la
  capacidad a 68,63 — **todavía por debajo de 68,92**. No cambia ninguna decisión de release, y por
  eso no se compra el riesgo de comparar dos bancos.
- **Las dos versiones quedan marcadas** para que nadie vuelva a leer la equivocada.

## 5 · T71 · `cobertura_coste` **no vuelve**

La ronda 91 lo retiró porque estaba **invertido**: premiaba consultar menos (estado 0,860 con `k = 1`
y **37** resueltas, 0,174 con `k = 6` y **45**). R144 y ADR 0189 lo sacaron de la fórmula y el peso
**no se redistribuyó**.

**El contrato de generación no arregla una curva invertida.** La inversión es del cociente
`resueltas_por_1000_tokens / del_router`, no de la longitud de la respuesta: acortar las respuestas
mueve el numerador y el denominador **en la misma dirección**. Para reabrirlo haría falta una
medición con el contrato nuevo sobre su banco, y esa medición **no está en el presupuesto de esta
ronda**.

Queda **retirado**, con su margen de 4,0000 publicado para que se vea lo que costaría reabrirlo bien.

## 6 · Lo que la ronda 92 cambia en la manifestación

**Nada, y eso es un resultado.** La ronda 92 movió **seis ítems del contrato** (+4,774) y **ningún
eje**. La manifestación del tejido se mide con sus propios bancos y no con la respuesta del producto:
son dos preguntas distintas y la ronda las mantiene separadas.

$$\text{capacidad} = \underbrace{2{,}25}_{\text{ejes}} + \underbrace{65{,}98}_{\text{ítems}} = \mathbf{68{,}23}$$
