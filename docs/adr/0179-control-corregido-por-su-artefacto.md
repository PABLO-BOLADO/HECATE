# ADR 0179 · El control del tablero se corrige cuando el tablero lo desmiente

- **Fecha**: ronda 90 · **Estado**: aceptado
- **Regla afectada**: [R135](../verify.md) · **Modifica**: [ADR 0175](0175-board-ordering.md)
- **Descubierto por**: el paso 114 de `scripts/verify.sh`, que se puso en rojo contra su propio
  artefacto.

## 1 · El hecho

El ADR 0175 fijó que el orden de ataque de una ronda es el producto `margen × antigüedad`, y R135 lo
hizo comprobable. La comprobación se escribió así:

> **Los tres primeros puestos del tablero citan el mismo fichero fuente.**

Ese criterio no salió de una medición. Salió del §4.1 del prompt 90, que afirmaba que los tres
primeros puestos leían `policies-ab-v39.json`. La regla **codificó la afirmación del enunciado**.

Cuando el tablero se construyó con las antigüedades reales (T12, `6bed948`), los tres primeros
puestos resultaron ser:

| puesto | ítem | antigüedad | producto | fuente |
| ---: | --- | ---: | ---: | --- |
| 1 | `latencia_p50` | 39 | 117,0 | `policies-ab-v39.json` |
| 2 | `calidad_del_banco` | 33 | 57,5 | `policies-ab-v39.json` |
| 3 | `tareas_compuestas_resueltas` | 12 | 46,6 | `collective-intelligence-v78-p1.json` |

**Dos, no tres.** El tercero lee el artefacto de la ronda 78 porque su fuente no se ha vuelto a
medir desde entonces — que es justamente el hallazgo N2 de esta ronda.

El paso 114 se puso en rojo, y con él se cayó el push de la fase 1 (`f46fd74`).

## 2 · Por qué no se arregla el tablero

La tentación obvia es cambiar el tablero hasta que cuadre: subir `tokens_por_tarea` al tercer puesto
(antigüedad 39, `policies-ab-v39.json`) o reordenar por margen. Las dos cosas son falsas:

- `tokens_por_tarea` tiene producto **30,1**, por debajo de 46,6. Ponerlo tercero sería mentir en la
  columna que el tablero publica.
- Ordenar por margen es exactamente lo que el ADR 0175 prohíbe, y es lo que hizo fracasar tres rondas.

**El tablero dice la verdad y el control decía la mentira.** Se corrige el control.

## 3 · El criterio nuevo

Se sustituye el «mismo fichero» por cuatro comprobaciones que sí dependen de la causa:

| # | criterio | qué impide |
| ---: | --- | --- |
| 1 | el tablero existe y publica columnas de antigüedad y producto | la tabla que no se puede recalcular |
| 2 | ≥ 3 filas de datos | el tablero de una fila que pasa por existir |
| 3 | el producto es **no creciente** en toda la tabla y **estrictamente decreciente** en los tres primeros puestos | el orden tecleado a mano, y el empate sin desempate declarado |
| 4 | los tres primeros puestos tienen **antigüedad ≥ 3** | que un margen enorme compre un puesto con fuente fresca |
| 5 | **al menos 2 de los 3** primeros tienen la fuente retirada, cruzando el documento con `PROCEDENCIA` de `compute-capacity.py` | creerse lo que el documento dice de sí mismo |
| 6 | `compute-capacity.py` declara `RONDA_ACTUAL` y `PROCEDENCIA` | que la antigüedad sea una columna escrita a mano |

El criterio 3 admite empates **fuera** de la cabecera porque media docena de ítems tienen margen 0 y
producto 0: exigir un orden estricto entre ellos inventaría un desempate que nadie ha declarado. En
los tres primeros sí se exige, porque dos ítems con el mismo producto arriba significan que el
criterio no distingue.

El criterio 5 es el que de verdad gobierna. Sin él, la regla se puede satisfacer con un tablero que
ponga en cabeza tres ítems frescos y muy abultados, que es exactamente el error que el ADR 0175
documenta.

## 4 · Los criterios nuevos son más estrictos, no más blandos

| | criterio anterior | criterio nuevo |
| --- | --- | --- |
| recalcula el orden | no | **sí** (no creciente + estricto en cabecera) |
| exige antigüedad mínima | no | **sí** (≥ 3) |
| cruza con `PROCEDENCIA` | no | **sí** (2 de 3 con fuente retirada) |
| número de condiciones | 4 | 7 |

El criterio anterior se satisfacía con un documento que **mencionara** el fichero tres veces. El
nuevo no se satisface sin que el orden sea aritméticamente correcto y la cabecera esté apoyada en
fuentes viejas de verdad.

## 5 · El control negativo, que es lo que faltaba

La primera versión de la regla nunca se ejercitó contra un caso malo: cuando se escribió, el
tablero no existía y la regla tomaba la rama «artefacto ausente». Pasó el paso 114 durante toda la
fase 0 **sin haber comprobado nada**.

Se añaden dos controles negativos a `scripts/autoprueba-reglas-v90.py`:

| caso | tablero de prueba | debe salir |
| --- | --- | --- |
| `R135b` | producto 10, 40, 5 (desordenado) | rojo |
| `R135c` | cabecera con antigüedad 0 y 1 | rojo |

Resultado: **9 negativos detectados, 7 positivos limpios.** Antes eran 7 y 7.

## 6 · La lección, que es la de siempre y por eso se escribe

**Un control que codifica el resultado que el enunciado esperaba no gobierna nada, y además avisa de
lo contrario de lo que importa.** Es la misma forma que la ronda 87 encontró tres veces: un campo que
se publica y no se lee, una tolerancia que no caza su deriva, un `condición` de ADR escrito por lo
que la propuesta *iba a* producir.

Aquí la variante es nueva: el control **sí** se leía, pero comparaba contra una frase del prompt en
lugar de contra la causa. Y sólo se descubrió porque el artefacto que debía vigilar llegó a existir.
Un control sobre un artefacto que aún no existe no está verde: está **sin ejercer**, y el paso 114
llevaba cinco días diciendo «en verde» sobre esa nada.

## 7 · Lo que no se toca

- **El tablero no se reordena.** Publica lo medido.
- **El ADR 0175 sigue vigente** en su tesis: el producto es el orden.
- **El umbral de antigüedad (3) no se ajusta** al resultado. Se declara como constante con su motivo
  y hoy los tres primeros lo cumplen con 39, 33 y 12.

## 8 · Verificación

```bash
python scripts/check-rules.py --solo-tablero-ordenado
# . tablero: 23 items; producto decreciente; los 3 primeros con antiguedad >= 3
#   y 2 de ellos con fuente retirada
# las 1 comprobaciones en verde

python scripts/autoprueba-reglas-v90.py
# autoprueba en verde: 9 negativos detectados y 7 positivos limpios
```
