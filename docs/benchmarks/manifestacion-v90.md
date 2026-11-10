# Manifestación del tejido · los cuatro ejes, ronda 90 (v90 · T62)

> Ronda 90, T62. **R78** (cuatro ejes), **R82** (la superioridad es por construcción), **R126**
> (cada eje declara su resolución).
>
> Cuatro artefactos, uno por línea, con el banco, el control negativo, el nivel y el cuello. Lo que
> cambia esta ronda es **una fila**: la cobertura se re-deriva con dos células y con un denominador
> que reproduce.

## La tabla

| eje | banco | control negativo | **nivel** | **cuello** | **resolución** | ¿cuenta? |
| --- | --- | --- | --- | --- | ---: | --- |
| **capacidad** | `examples/ciego-1-v82.json` · sello `a64c19bf…9045` · 80 tareas | señal 0,3750 → barajado 0,0000 · **`efecto real`** | **0,3750** (`3` de `5+3`) | muestra: `n = 8`, hacen falta **7 de 8** | **0,125** | **no medible** |
| **cobertura** | `examples/ciego-1-v82.json` · mismo sello | señal 0,6714 → barajado 0,0000 · **`efecto real`** | **0,6714** | tokens: 4 787 para 43 resueltas | **0,04 pts** | sí |
| **coherencia** | `examples/ciego-1-v82.json` · mismo sello | señal 0,3750 → barajado **0,5208** · **`efecto real (negativo)`** | ~~0,3750~~ | **su propio control la refuta** | — | **RETIRADA** |
| **versatilidad** | bancos sellados v88 | señal 0,0000 → barajado 0,0000 · **`fragil`** | **0,0000** | **calidad del pool** | **1,00 pts** | sí (y da 0) |

## Lo que cambia respecto a la ronda 88, y es una sola cosa

| | ronda 88 | **ronda 90** |
| --- | ---: | ---: |
| capacidad | 0,3750 | 0,3750 (**sin cambio**, y medido por qué) |
| **cobertura** | 0,4410 | **0,6714** |
| coherencia | retirada | retirada |
| versatilidad | 0,0000 | 0,0000 |

La cobertura sube 0,2304. **El 100 % de esa subida es coste**: las resueltas no cambian (43 → 43) y
los tokens bajan 2 674. El eje divide por el coste a propósito, así que eso es lo que mide; pero no es
una mejora de aciertos y no se presenta como tal.

## Lo que dice cada fila

### Capacidad · `0,3750`, y **sigue no medible**

`3` tareas a favor del tejido, `5` a favor del router, `8` discordantes, `p = 0,7265625`. Con `n = 8`
la significación exige **7 de 8**. El pool de 2 **no lo mueve**: `k = 2` y `k = 3` dan 0,500 los dos,
porque la tercera célula no cambia quién gana en ninguna de las 80 tareas de este banco.

Y el estudio de la fase 5 encontró algo que **no se cobra**: con `sintesis_por_tipo` el eje daría
**0,500**, pero el delta es exactamente un paso de la resolución, `p` sube de 0,7266 a **1,0**, y es un
cambio de método de composición sin ablación (R106). Un número que sube mientras su evidencia
desaparece no es una mejora.

### Cobertura · `0,6714`, `efecto real`

Razón entre magnitudes: `8,9827` tareas resueltas por 1000 tokens del tejido frente a `13,3790` del
router. **El control negativo decide**: barajar las tareas lleva la señal a `0,0000`.

Dos correcciones se aplicaron y **las dos bajan la cifra**:

1. **el denominador no reproducía.** La fórmula leía `13,0678`, de la ronda 82; re-medido da
   `13,3790`, y ese valor ya estaba en `ejes-ciegos-v87.json` desde la ronda 87. Con el que reproduce,
   el estado es 0,6714 en vez de 0,6874.
2. **la curva completa.** Medir sólo `k = 2` y `k = 3` habría escondido que el máximo del eje está en
   `k = 1` (`0,8605`, con **seis tareas menos** resueltas). El eje puntúa mejor la configuración que
   resuelve peor, y eso está publicado en `banco-cobertura-v90.md`.

### Coherencia · retirada por su control

Sin cambio desde la ronda 87. Su señal real (0,3750) **está por debajo** de su barajado (0,5208): el
sistema aprovecha menos que tirar un dado. R121: aporta 0 y su peso **no se redistribuye**.

### Versatilidad · `0,0000`, `fragil`

Gana **0** de las categorías exigidas. Su control comprueba lo contrario que los demás —que el barajado
**no fabrique** victorias— y no las fabrica. Un eje en el suelo no puede caer: el 0 es el dato.

## La suma de resoluciones, y por qué importa

| eje | resolución | peso | paso en puntos de capacidad |
| --- | ---: | ---: | ---: |
| capacidad | 0,125 | 0,06 | **0,75** |
| cobertura | 1 tarea / 1 token | 0,04 | **0,04** |
| versatilidad | 1 categoría de 2 | 0,02 | **1,00** |
| coherencia | — | 0,00 (retirada) | **0,00** |
| | | | **Σ = 1,79** |

**Σ = 1,79 < 2,00 = R38.** Un paso mínimo en cada eje **no paga un minor**. Es la lección de la fase
0 (`resolucion-ejes-v88.md`) y sigue vigente en la ronda 90: la cobertura se movió 0,2304 porque su
resolución es fina (1 tarea), no porque el sistema haya cambiado de escala.

## Lo que este documento no afirma

- **No afirma** que los cuatro ejes mejoren. Dos no se mueven, uno está retirado y uno mejora sólo en
  coste.
- **No declara `artefacto` global.** R82 lo prohíbe: la superioridad es por construcción; lo que se
  mide es cuánto se manifiesta.
- **No re-mide** capacidad, coherencia ni versatilidad. Cita sus artefactos.

## Reproducirlo

```bash
.venv/Scripts/python.exe scripts/build-eje-cobertura-v90.py   # cobertura, con la curva
.venv/Scripts/python.exe scripts/build-eje-capacidad-v90.py   # capacidad, estudio (no entra)
.venv/Scripts/python.exe scripts/check-rules.py --solo-resolucion-ejes
```
