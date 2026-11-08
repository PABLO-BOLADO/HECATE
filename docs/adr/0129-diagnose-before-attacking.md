# ADR 0129 · El bug raíz se diagnostica con una medición, y el orden lo impone el denominador

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R14, R42, R57, R75, R97
- **Ticket**: T6 de la ronda 83

## 1 · La regla, en una línea

**Antes de cambiar el pool o el juez se demuestra, con una medición sobre datos existentes, que la
causa del eje que no manifiesta está donde se dice que está.** Un diagnóstico sin cifra es una
hipótesis; una hipótesis no autoriza a tocar código.

## 2 · Por qué esta regla era necesaria, con el caso que la creó

El prompt 83 abrió con un diagnóstico de cuatro bugs y una causa raíz declarada:

> «la política de selección está **anti-correlacionada con la contribución**. Está eligiendo células
> baratas, no contributivas. Es un problema de **la función de coste del router**.»

**Ese código no existe en la ruta que se midió.** `scripts/measure-ejes-v82.py` elige con
`elegir_del_tejido`, que es self-consistency: mayoría por recuento y desempate por **confianza
declarada por la célula**. No hay ninguna función de coste, ninguna ponderación por precio y ningún
router en ese camino.

El coste de no haber aplicado R97 habría sido: **reescribir la política de selección y volver a medir
seis bancos para descubrir que el eje no se movía**, porque el defecto estaba en el cociente y en la
agregación, no en la selección.

## 3 · El procedimiento obligatorio

1. **Reproducir la cifra** desde el artefacto, no desde el documento.
2. **Localizar el numerador y el denominador en el código**, línea por línea, y escribir de dónde sale
   cada uno.
3. **Comprobar si el estadístico tiene un suelo o un techo estructural.** Si `usadas ≥ 1` por
   construcción, el cociente no puede bajar de 1/3 y el eje no puede caer — y entonces el eje no mide
   lo que dice medir.
4. **Comprobar que el control negativo baraja el MISMO estadístico.** Si el control usa otra
   distribución, la resta no estima un efecto.
5. **Escribir la cifra esperada del fix antes de aplicarlo.** Si el fix no la alcanza, el diagnóstico
   estaba mal y se publica como tal.

## 4 · El corolario incómodo

**Un diagnóstico puede refutar la premisa del prompt que lo encarga.** En esta ronda pasó con dos de
los cuatro bugs declarados:

| bug declarado | medición | veredicto |
| --- | --- | --- |
| #1 la política prioriza el coste bajo | no hay función de coste en la ruta medida | **falsado** |
| #2 los dos `Specialist` son el mismo modelo | `llama-3.2-3b` y `qwen2.5-3b`, nichos distintos | **falsado** |
| #3 el juez mide acuerdo | tres componentes, corrección sin verificación factual | **abierto** |
| #4 la agregación elige, no compone | 1 contribución superviviente de 3 consultadas, en las 5 políticas | **confirmado** |

**El proyecto no adopta un diagnóstico porque un prompt lo afirme.** Lo mide y, si no se sostiene,
lo escribe. La regla R1 prohíbe un verde que no compara con nada; esta extiende la misma exigencia a
los diagnósticos: **un bug que no se ha medido no es un bug, es una hipótesis.**

## 5 · Verificación

`check-rules.py --solo-diagnostico-antes` comprueba que:

1. `docs/operations/diagnostico-coherencia-v83.md` existe y declara una causa raíz **con cifra**.
2. El artefacto `examples/coherencia-v83.json` existe y cita el ADR 0125.
3. **Ningún cambio de pool o de juez** aparece en el árbol antes de que exista ese diagnóstico, es
   decir: `examples/pool-v81.json` no se modifica en esta ronda y el juez conserva sus tres
   componentes y sus pesos 40/40/20.
