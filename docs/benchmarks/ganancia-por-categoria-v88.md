# Ganancia por categoría · ronda 88

> **R115** ([ADR 0142](../adr/0142-category-gain.md)). La ganancia se publica **en total y por
> categoría**, y el criterio **no se mueve**.
>
> **Veredicto: NO CUMPLE.** Y no cumple por dos motivos distintos, los dos dichos aquí: las dos
> categorías medidas **pierden**, y el criterio pide tres.

## El criterio, declarado antes de medir

| campo | valor |
| --- | --- |
| categorías con ganancia | **3** |
| ganancia mínima por categoría | **+6** |
| cuándo se declaró | antes de la primera generación de la fase 2 |

## Lo que se midió

| categoría | banco | `n` | línea base (`seleccion`) | tejido (`composicion_por_pasos`) | **Δ** | ¿≥ +6? |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| **matemáticas** | `examples/banco-matematicas-v87.json` | 20 | 9 | 6 | **−3** | no |
| **razonamiento** | `examples/banco-razonamiento-v87.json` | 20 | 8 | 2 | **−6** | no |

$$\\text{categorías ganadas} = \\varnothing \\qquad \\text{ganancia positiva acumulada} = 0 \\qquad \\text{pérdida acumulada} = -9$$

## Los dos motivos, separados

### 1 · Las dos categorías que se midieron pierden

`−3` en matemáticas y `−6` en razonamiento. No es que la ganancia sea pequeña: es que el signo es
negativo. La composición por pasos **quita** tareas que la selección resolvía.

Y la ablación dice por qué: `composicion_sin_conclusion` da **`0/20`** en los dos bancos. Es decir,
la cadena de pasos **sin la conclusión** no resuelve ni una tarea. La composición no aporta
razonamiento: aporta un formato al que hay que pegarle la respuesta.

### 2 · Aunque hubiera ganado, faltaría la tercera categoría

El criterio pide **3** categorías. Los bancos de esta ronda tienen **1** (`banco-matematicas-v87.json`,
todas `matematicas`) y **1** (`banco-razonamiento-v87.json`, todas `razonamiento`). Son **2**.

$$\\text{categorías disponibles} = 2 < 3 = \\text{categorías exigidas}$$

**El criterio es inalcanzable con estos bancos, gane quien gane.** Se dice antes de que alguien
proponga «bueno, con dos categorías ya vale»: ese movimiento es exactamente lo que R115 prohíbe.

## Dónde está el instrumento de 7 categorías, y por qué no se usa

La única medición de esta ronda con 7 categorías es la hoja ciega del juez
(`examples/juez-hoja-ciega-v88.json`, 21 respuestas · 7 categorías). Pero **sus etiquetas son
humanas**:

| lo que hay | lo que falta |
| --- | --- |
| `examples/juez-etiquetas-v88.json` — 21 filas, plantilla | las 21 etiquetas puestas por una persona |
| el ingestor y la matriz 3×3 de `scripts/auditar-juez.py` | la hoja rellena |

**R125 prohíbe que el sistema ponga la etiqueta.** Un modelo que se autopuntúa no mide creatividad:
mide su acuerdo consigo mismo. Por eso el artefacto de etiquetas tiene 21 huecos y no 21 ceros.

## Lo que habría hecho falta

| requisito | estado | coste |
| --- | --- | --- |
| ≥3 categorías declaradas en el banco **antes** de sellarlo (R72) | no existe | construir el banco, después medir |
| +6 por categoría | no alcanzado | exige que la composición resuelva, hoy `6/20` y `2/20` |
| etiqueta humana para las 7 categorías de la hoja ciega | 21 huecos | ~15 min de una persona |

## Coherencia con la ronda

Esto **no es una cifra nueva**: es la misma derrota de P2, desglosada.

| lectura | cifra |
| --- | --- |
| P2 · contraste tejido vs mejor célula, matemáticas | 0 gana · 3 pierde · `p = 1,0000` |
| P2 · contraste tejido vs mejor célula, razonamiento | 0 gana · 6 pierde · `p = 1,0000` |
| R115 · ganancia por categoría | **0 categorías ganadas de 3 exigidas** |

**El resultado no cambia el criterio y el criterio no cambia el resultado.** Un criterio que se
ajusta al resultado deja de vigilar nada.

## Procedencia

| dato | fuente |
| --- | --- |
| resueltas por estrategia y categoría | `examples/composicion-bancos-v88.json` |
| ganancia por categoría, publicada | `examples/ganancia-por-categoria-v88.json` |
| composición sin conclusión = 0/20 | `examples/composicion-bancos-v88.json` → `estrategias.composicion_sin_conclusion` |
| el criterio de la ronda 86, sin tocar | `examples/fragmentos-v86.json` · `docs/benchmarks/ganancia-por-categoria-v86.md` |
