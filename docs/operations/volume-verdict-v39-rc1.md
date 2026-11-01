# Veredicto de volumen de la v3.9.0-rc1

> Cierre de la Fase 0 del prompt 62. **Seis tickets, seis commits, y por primera vez desde la v3.6.0
> la barra principal se mueve.**

## El recuento, con la REGLA DE ACTIVACIÓN

La regla nueva del prompt 62 es más estricta que la de envío: un ticket cuenta si `git grep`
encuentra su código **en el camino de la petición** y una medición muestra que el número cambia.

| # | ticket | commit | ¿en el camino? | medición |
| --- | --- | --- | --- | --- |
| 1 | protocolo del sidecar | `c2032a4` | **sí** — el cliente que se activa en el T4 | 4 notas distintas: 1,0000 / 0,3760 / 0,9902 / 0,0000 |
| 2 | `torch` a un hilo | `e07d5fc` | **sí** — arranque del sidecar y `conftest.py` | emulación de red 24,38 s → **17,20 s**, precisión 0,8469 idéntica |
| 3 | stub de WSL | `6012337` | **no** — higiene de herramienta | 9 tests; el test se cayó en la trampa que vigila |
| 4 | **juez en `ingress`** | `970861b` | **sí** | **+10,68 puntos**, −51,3 % tokens, p50 4911 → 2859 ms |
| 5 | la referencia | `129f6da` | **sí**, y no se revierte | metrica_21 idéntica: el coste de 0,68 es del arnés, no de `ingress` |
| 6 | el bar oficial | `0a59697` | **sí** — es un paso de `verify.sh` | 21/21, y falla de verdad si se revierte el T4 |

**5 de 6 activan.** El 3 es higiene declarada, y se dice.

## Lo que hay que leer, y no es «6/6 enviados»

### El número, por fin

```text
quien elige la celula         score   tokens    p50 ms    p95 ms
MockEvaluator (antes)        0.4578     24.1      4911     15202
EmbeddingJudge (ahora)       0.5645     11.8      2859     12296

delta: +0.1068 puntos · -12.4 tokens (-51.3 %) · -2052 ms de p50
```

**+10,68 puntos.** El doble de los 5 que pedía el ticket. Sobre una escala de 1.

Y la causa importa más que la cifra: `llama-3.2-3b` gasta **24,1 tokens** frente a **11,8**, y es
1,72× más lenta. El juez de longitud **la prefería por ser la más verbosa**. Cinco releases de
políticas basadas en contenido no podían ganar porque el instrumento elegía al rival más débil y más
caro.

### Lo que sigue sin moverse, y se publica

`utility_matching` sigue en 0,5282 contra 0,5645: **−3,63 puntos, 6,43 % peor**. No se ha arreglado,
y no se ha fingido que sí.

La diferencia con las cinco releases anteriores es que ahora **está en la tabla de `verify.sh`, cada
vez, con su columna `en camino`**:

```text
utility_matching [arnes]      0.5282     15.5       60     2603   55.79   -0.0363         no
```

Ese `no` es el hallazgo del ticket 6 y vale más que el ticket entero: `PoliticaDeRepartoConFallback`
**no decide nada en producción**. `git grep -n "\.elige(" -- crates/core/hecate-node/src/` no
devuelve nada, y `ingress.rs:3318` lo dice con todas las letras. Lo que elige peer es
`calidad_ajustada_de`, la calidad bayesiana de `PeerReliability` — que **sí** alimenta el juez.

Así que la política de reparto del organismo nunca ha estado ejecutándose en el camino de la
petición. Eso explica retroactivamente por qué cinco releases de ajustes a esa política no movieron
nada: **no había nada que mover**. Lo que movía era el juez, y se activó hoy.

### Las tres premisas falsas de la Fase 0

| ticket | premisa | realidad medida |
| --- | --- | --- |
| 1 | «el bug del protocolo sigue vivo» | se cerró en `b17fa37`; faltaba el test |
| 2 | «arreglar `conftest.py` que importa torch» | **no había `conftest.py`** en el repo |
| 3 | «detectar el stub dentro de `count-tests.sh`» | el stub **no lee el script**: imposible |
| 5 | «la referencia cuesta 0,68 puntos en `ingress`» | los 0,68 son de un leave-one-out del arnés |
| 6 | «falla si `utility_matching` < constante» | esa política **no está en el camino** |

Cinco de seis. Cada una está demostrada con `git grep` o con una medición, y la corrección está en el
código y en su documento.

## Release

- Versión `3.9.0-rc1` en `Cargo.toml`, `CITATION.cff`, `README.md`, `STATUS.md` y `CHANGELOG.md`.
- `next_version` sigue en `3.9.0`: el incremento de menor de un `-rc1` es el release final.
- `verify.sh` **21/21**, `check_metrics.py` y `check_versions.py` exit 0.

Es un **release candidate** y no un `v3.9.0` porque el umbral de `v3.9.0` es **≥16 tickets con
activación** y hay **5**. Fingir lo contrario sería exactamente el patrón que este prompt vino a
romper.

## Lo que queda para `v3.9.0`

Las Fases 1 y 2: 10 inventos y 7 papers, cada uno con activación medida. Con uno más de la Fase 0 se
llegan a los 6 de `v3.9.0-rc1`… ya cumplidos; para `v3.9.0` hacen falta 11 más.

Y una condición de reapertura que esta release deja servida: **si se cablea
`PoliticaDeRepartoConFallback` al camino de la petición**, su fila pasa a `en camino: si`, el margen
de 0,01 se le aplica, y el gate se pondrá rojo. Entonces habrá que arreglar la política o retirarla —
que es la conversación que cinco releases evitaron tener.
