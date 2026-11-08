# Ronda 82 · cierre honesto

> **No está completa.** 18 tickets cerrados, 1 parcial, 1 abierto y **40 sin empezar**. Este
> documento lo dice antes de cualquier cifra, porque el cierre de la ronda 81 declaró 68 de 68 con
> 23 documentos sin escribir y eso es exactamente lo que R89 existe para impedir.

## 1 · Las cifras, con su fuente

| | valor | fuente |
| --- | ---: | --- |
| capacidad | **70,38 %** | `scripts/compute-capacity.py` |
| capacidad anterior (`v4.3.0`) | 74,41 % | misma fórmula de 22 ítems |
| **delta** | **−4,03** | `examples/capacity-delta-v82.json` |
| umbral de R38 | +2,00 | [ADR 0040](../adr/0040-non-negotiable-rules.md) |
| **veredicto** | **no cumple** | → `v4.3.1` |
| suma de pesos | **1,00** | columna al pie de `compute-capacity.py` |

### Los cuatro ejes, medidos sobre bancos ciegos disjuntos

| eje | peso | estado | aporta | control negativo |
| --- | ---: | ---: | ---: | --- |
| capacidad | 0,06 | **0,4444** (4/9) | 0,0267 | `efecto real` (→ 0,0000) |
| cobertura/coste | 0,04 | **0,4205** | 0,0168 | `efecto real` (→ 0,0000) |
| coherencia | 0,03 | **0,3750** (90/240) | 0,0112 | **`efecto real (negativo)`** (contra 0,5208 de azar) |
| versatilidad | 0,02 | **0,0000** (0/2) | 0,0000 | `fragil` |
| | **0,15** | | **0,0547** | |

## 2 · Los tres huecos que la ronda venía a cerrar

| hueco | estado | evidencia |
| --- | --- | --- |
| **medir la tesis no estaba en la fórmula** | **cerrado** | R88 · 4 ejes con 0,15 de peso · [ADR 0118](../adr/0118-capacity-4-axes.md) |
| **68 tickets cerrados con 23 documentos sin escribir** | **cerrado** | R89 · 23 documentos escritos · cierre con `ruta_pedida` |
| **ningún banco ciego** | **parcial** | R91 · dos bancos disjuntos y sellados; **ceguera parcial declarada** |

El tercero es **parcial** y se dice con esas palabras: los bancos son ciegos respecto a la
**selección** (sellados antes de medir) y **no** respecto a la **generación** (las 840 respuestas ya
existían en `emergence-raw-v2.json`). No hay un segundo corpus de tareas en el proyecto.

## 3 · Lo que ningún documento de esta ronda decía antes

### La coherencia está por debajo del azar

$$\text{real} = 0{,}3750 \;<\; \text{azar} = 0{,}5208$$

El tejido aprovecha **90 de 240** consultas. Elegir al azar cuántas aprovechar daría más. El cuello
es la **agregación por mayoría**: se consultan tres células y se descarta la que no vota con las
otras dos, aunque sea la correcta.

Ese hallazgo salió del **control negativo**, no de la cifra. Sin el barajado, la coherencia habría
seguido publicándose como 0,5000 —una constante de diseño que no depende del sistema— y el problema
no se habría visto.

### La versatilidad no está rota, está vacía

El tejido gana **1 de 7** categorías (depuración, por 0,0189) y **ninguna de las 2 exigidas**. Con 0
victorias exigidas no hay nada que un control pueda tumbar, y por eso su desenlace es `fragil` y no
`efecto real`: la comprobación se invierte —que el barajado no fabrique victorias— y se cumple.

## 4 · Lo que queda abierto

| ticket | qué es | por qué no se cerró |
| --- | --- | --- |
| **T9** | re-auditar el inventario de **151** tickets con `ruta_pedida` | el auditor sigue comparando la existencia del artefacto, no la ruta pedida. Cobertura real: 21 de 151 (14 %) |
| **T21–T60** (40) | fases 3 a 6: bancos ciegos completos, ataque a los cuellos, paper v5, decisión de release | no empezados |

**No se inventan filas para ellos.** `examples/round-closure-v82.json` los lista por `id` en
`no_iniciados`, sin artefacto, que es el estado real.

## 5 · Las reglas, una línea cada una

| regla | qué impone | comprobación |
| --- | --- | --- |
| **R88** | los 4 ejes pesan 0,15 y los 25 pesos suman 1,00 | `check-rules.py --solo-capacidad-4ejes` |
| **R89** | `ruta_pedida` y `artefacto` son dos campos; consolidar exige ADR | `--solo-ruta-artefacto` |
| **R90** | el delta declara contra qué release compara; sin cumplir → `.1` | `--solo-r38-reformulada` |
| **R91** | dos bancos con sello `sha256`, disjuntos, y la medición cita el sello | `--solo-bancos-ciegos` |
| **R92** | un control negativo por eje, con desenlace y cifra barajada | `--solo-control-negativo` |

`verify.sh`: **79 pasos** (73 con `SKIP_RUST=1`, 71 con `SKIP_PYTHON=1`, 60 con las dos). Los cinco
nuevos son el 75 al 79.

## 6 · Lo que esta ronda **no** puede afirmar

- **No puede declarar la tesis.** Capacidad 4 de 9 con `p = 1,0` en el banco 1 y `p = 0,79` en el
  banco 2. Dirección correcta, potencia insuficiente.
- **No puede decir que el sistema mejoró.** Baja 4,03 puntos y la bajada se publica.
- **No puede decir que los bancos son ciegos.** Son ciegos **a medias**, y la mitad que falta está
  declarada en el [ADR 0121 §7](../adr/0121-blind-banks-v82.md).
- **No puede cerrar la ronda.** 40 tickets sin empezar.

## 7 · El release

**`v4.3.1`, no `v4.4.0`.** R38 exige +2,00 y hay **−4,03**. Tres rondas seguidas sin mover la cifra
hacia arriba (`v4.1.0 → v4.2.0 → v4.3.0 → v4.3.1`) es la condición que R90 añadió para **declarar
el incumplimiento y emitir `.1`** en lugar de estirar el `vX.Y.0`.

**No se etiqueta nada sin volver a pasar `verify.sh`.** La `v3.9.0-rc1` se etiquetó sin hacerlo y
dejó cuatro tests rojos en `main`.

## 8 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/build-blind-banks-v82.py     # sella los dos bancos
.venv/Scripts/python.exe scripts/measure-ejes-v82.py          # mide y controla
.venv/Scripts/python.exe scripts/build-ejes-v82.py            # cuatro artefactos
.venv/Scripts/python.exe scripts/compute-capacity.py          # 70,38 %
.venv/Scripts/python.exe scripts/build-round-closure-v82.py   # 18 / 2 / 40
for f in capacidad-4ejes ruta-artefacto r38-reformulada bancos-ciegos control-negativo; do
  .venv/Scripts/python.exe scripts/check-rules.py --solo-$f
done
bash scripts/verify.sh                                        # 79 pasos
```
