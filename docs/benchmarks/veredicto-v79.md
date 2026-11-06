# Veredicto de la ronda 79: **artefacto**

- **Fecha:** 2026-11-06
- **Tickets:** T25, T28
- **Reglas:** R57, R72, R73, R75 · [ADR 0104](../adr/0104-fragile-or-artifact.md)
- **Decisión:** **veredicto: artefacto** — la línea de inteligencia colectiva actual se cierra con ADR.

## 1 · El veredicto, sin rodeos

> **El efecto de banda 0,60 no se reproduce en ninguno de los dos bancos ciegos.** `p = 0,125` en el
> primero y `p = 0,50` en el segundo, con el control negativo alcanzando **exactamente el valor real
> en los dos**. Por R75 eso es **artefacto**.

Las dos salidas intermedias que R75 declara **prohibidas** como sustituto de un veredicto quedan
fuera de este documento: el resultado es uno de los tres, y es `artefacto`.

## 2 · Las dos mediciones que lo deciden

| banco ciego | fuente | `sha256` | tareas reales | tejido | célula | `p` | control negativo |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| **1** | `temas-a.json` (vida cotidiana) | `69c880a4…` | 50 | **3** | 0 | **0,125** | media 1,5 · **máx 3** |
| **2** | `temas-b.json` (tecnología y deporte) | `32330d9a…` | 59 | **1** | 0 | **0,500** | media 0,15 · **máx 1** |

**Umbral de R57 y R75: `p < 0,05` en los dos bancos.** Resultado: `0,125` y `0,500`. **Cero de dos.**

## 3 · El control negativo es la prueba que remata

En los dos bancos, **barajar `requires` reproduce el valor real**:

| banco | valor real | máximo del barajado | ¿el barajado alcanza la señal? |
| --- | ---: | ---: | --- |
| ciego 1 | 3 | **3** | **sí, exactamente** |
| ciego 2 | 1 | **1** | **sí, exactamente** |

Un instrumento cuyo barajado produce el mismo recuento que la señal **no está midiendo la señal**. No
es que el efecto sea pequeño: es que lo que el banco mide, el barajado también lo produce.

## 4 · Las cuatro formulaciones, en los dos bancos

| formulación | ciego 1 · real | ciego 1 · `p` | ciego 1 · control | ciego 2 · real | ciego 2 · `p` | ciego 2 · control |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **P1** concatenar | 3 de 50 | 0,125 | **3** | 1 de 59 | 0,500 | **1** |
| **P2** por paso | 0 de 66 | 1,000 | 0 | 1 de 73 | 0,500 | **1** |
| **P3** primera frase | 3 de 48 | 0,125 | **3** | 1 de 59 | 0,500 | **1** |
| **P4** paso con confianza | 0 de 66 | 1,000 | 0 | 0 de 73 | 1,000 | 1 |

**Ocho mediciones ciegas, cero con `p < 0,05`.** Y en **siete de las ocho** el control negativo alcanza
o supera el valor real; en la octava (P4 · ciego 2) el real es 0 y el barajado saca 1, es decir el
barajado **gana** al tejido.

**P2 y P4 dan el mismo score híbrido** (0,3985 en el ciego 1, 0,3523 en el ciego 2) porque P4 delega
en P2. Publicarlas como dos formulaciones independientes sería inflar el recuento de intentos; se
publican como una medida con dos etiquetas.

## 5 · La comparación que cierra el caso

| banco | construido | conocimiento previo del efecto | tejido | `p` |
| --- | --- | --- | ---: | ---: |
| 40 (P76) | antes de medir el efecto | **ninguno** | 6 | 0,0156 |
| 61 (P77) | después del de 40, **contiene al de 40 entero** | sí | 7 | 0,0078 |
| 76 (P78) | después, **contiene al de 61 entero** | sí | 11 | 0,00049 |
| 49 (validación) | después, misma fuente `judge-tasks` | sí | 1 | 0,50 |
| 68 (validación P2) | después, **48 de 49 pares del de 49** | sí | 0 | 1,00 |
| **ciego 1 (v79)** | **desde fuente neutral, sellado antes de medir** | **no** | **3** | **0,125** |
| **ciego 2 (v79)** | **desde otra fuente neutral, sellado antes de medir** | **no** | **1** | **0,500** |

**El efecto solo aparece en los bancos que crecieron por contención unos de otros.** Los dos bancos
construidos sin saber el resultado no lo reproducen, y en ellos el barajado empata con la señal.

## 6 · Qué se cierra exactamente, y qué no

**Se cierra:** la afirmación de que **la composición de respuestas de este pool produce capacidad
emergente medible con `EmbeddingJudge` en la banda 0,60**. No está sostenida por ninguna medición
ciega.

**No se cierra, y se dice para que nadie lo lea de más:** la tasa del efecto **no** es cero. El banco
ciego 1 con `N = 50` tenía potencia 0,31 a `r = 0,08`; ver 3 de 50 es compatible con una tasa del
11,5 % (`P(X ≤ 3) = 0,159`). **Lo que este veredicto descarta es que la tasa llegue a lo que el banco
ampliado reportaba y que el instrumento distinga señal de barajado.**

## 7 · Lo que hay que reconstruir antes de volver a medir

| pieza | por qué falló | qué exige la reconstrucción |
| --- | --- | --- |
| **el juez** | el barajado empata con la señal en los dos bancos | un juez que **no** premie paráfrasis: verificación por pasos, no similitud de embeddings |
| **el banco** | los bancos anteriores eran superconjuntos unos de otros | fuente neutral y sello previo, que ya existe (R72) |
| **el pool** | 1 `Specialist` en 6 células; A vale 0 por construcción | ≥ 2 `Specialist` con nichos distintos (R76), hoy imposible: ver [`pool-nuevo-v79.md`](pool-nuevo-v79.md) |
| **la formulación** | P2 y P3 no superan a P1 ni en el banco ampliado | composición **por pasos con verificación**, no concatenación de textos |

**Orden obligatorio (ADR 0104):** primero el juez, después el banco, después el pool, después la
formulación. Reconstruir el banco sin arreglar el juez repite esta ronda con otro fichero.

## 8 · Por qué esto es progreso y no un fracaso

Cuatro rondas publicaron `p = 0,0078` como si fuera un descubrimiento. La razón por la que nadie lo
había desmentido es que **todos los bancos eran superconjuntos del primero**: confirmar en el de 61
era confirmar el de 40, y el de validación se construyó con la misma fuente.

Esta ronda construyó, por primera vez, dos bancos **desde fuentes neutrales, sellados antes de
medir, con cero tareas de origen compartidas con `judge-tasks.json` y cero compartidas entre sí**. Y
en ellos el efecto no aparece.

**Un resultado negativo con instrumento ciego vale más que cuatro positivos con instrumento
contaminado.** Eso es lo que se publica.
