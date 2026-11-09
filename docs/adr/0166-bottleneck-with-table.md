# ADR 0166 · R134 · El cuello se nombra con su tabla, y la tabla manda

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 89
- **Reglas**: R134 (nueva), R97, R107, R75

## Contexto

**El defecto que cierra, y es de la ronda anterior.** `docs/benchmarks/bancos-componibles-v88.md`
publica esta tabla en la línea 124:

| células en el consenso | matemáticas | razonamiento |
| --- | ---: | ---: |
| las 2 mejores | 0,5973 | 0,4867 |
| las 3 mejores | 0,6533 | 0,4431 |
| las 6 | 0,6385 | 0,4327 |

**Y ocho líneas después concluye:**

> **Ninguna configuración alcanza a la mejor célula.** El cuello no está en cómo se agrega: está en
> que cuatro de las seis células están por debajo de 0,50 en matemáticas.

**La primera frase es correcta y la segunda no se sigue de ella.** La tabla dice que **las tres
configuraciones pierden** contra la mejor célula (0,7446). Que el pool sea débil explica *por qué*
votar no ayuda; **no explica por qué votar es PEOR que no votar**. Eso es un coste de la agregación, y
tiene cifra.

## El coste de la agregación, medido

| configuración | nota | coste contra la mejor célula |
| --- | ---: | ---: |
| **mejor célula sola** (`llama-3.2-3b`) | **0,7446** | — |
| consenso, las 2 mejores | 0,5973 | **−0,1473** |
| consenso, las 6 | 0,6385 | **−0,1061** |
| consenso, las 3 mejores (= el que lee la fórmula) | 0,6533 | **−0,0912** |

En razonamiento: mejor célula **0,5696**, tejido **0,4431**, coste **−0,1265**.

**El coste no desaparece al cambiar el tamaño del grupo** (0,1473 · 0,0912 · 0,1061). Eso descarta
«el grupo era demasiado grande» y «el grupo era demasiado pequeño». Lo que queda es el método.

## La decisión

**R134.** Tres obligaciones:

1. **Nombrar un cuello exige una tabla que lo demuestre**, no una frase. La tabla va al lado del
   nombre, en el mismo documento.
2. **Si la tabla contradice el nombre, gana la tabla.** Se corrige el nombre y se publica la
   corrección **con su cifra**.
3. **Un cuello se nombra por su coste medido en puntos**, no por su categoría («el pool», «el juez»,
   «el hardware»). Una categoría no se puede atacar; un coste de 0,1473 sí.

## El nombre corregido

| antes (ronda 88) | ahora (ronda 89) |
| --- | --- |
| «el cuello no está en cómo se agrega; está en la calidad del pool» | **«la agregación destruye 0,0912–0,1473 puntos porque vota en vez de verificar»** |

**Los dos hechos son ciertos y son dos cuellos distintos, con costes distintos:**

| cuello | coste medido | ¿atacable sin modelos nuevos? |
| --- | ---: | --- |
| **la agregación vota en vez de verificar** | **0,1473** | **sí**: se implementa corrección mutua |
| la calidad del pool (4 de 6 células < 0,50) | no aislado por sí solo | no: exige modelos nuevos (R41) |

**Se ataca el primero**, porque tiene coste y tiene remedio. El segundo queda nombrado y **no se
toca**: comprar hardware está aparcado por política.

## Por qué esto no es un cambio de vocabulario

La diferencia práctica está en qué se hace después:

- «el cuello es el pool» → no hay nada que hacer salvo comprar modelos → el ticket se cierra
  `propuesta_con_ADR` y la ronda no avanza.
- «la agregación cuesta 0,1473 porque vota» → hay un método que no existe y que **no necesita
  modelos nuevos**: corrección mutua, que descarta la respuesta que no se sostiene en vez de
  promediarla.

**El nombre cambia la fase 2 de «imposible» a «19 tickets de trabajo».**

## Consecuencias

- `docs/operations/cuello-v89.md` con la tabla de candidatos, su coste y el elegido.
- `check-rules.py --solo-cuello-con-tabla` exige el documento, que cite **0,1473** y **0,0912**, y que
  la tabla de candidatos tenga al menos cuatro filas con `¿se ataca?`.
- La ronda 88 no se corrige en su documento fechado: se enmienda aquí, con la cifra.

## Lo que no se hace

- **No se declara `artefacto` el efecto global** (R82): la superioridad es por construcción y lo que
  se mide es cuánto se manifiesta.
- **No se re-mide la composición por pasos**: es otro método y R14 prohíbe repetir lo falsado. Lo que
  se mide es **corrección mutua**, que no se ha medido nunca.
