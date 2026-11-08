# El banco ciego 2 · la réplica que no comparte origen con la primera

> **Estado:** **no construido**. Segundo banco de R91, con **fuente distinta** al banco 1.
>
> Regla: **R91** ([ADR 0121](../../adr/0121-blind-banks-v82.md)).

## 1 · Qué lo hace distinto del banco 1

No basta con ser «otro fichero». R91 pide **fuente distinta**, y aquí está el porqué en una línea:

> Dos bancos que comparten origen no son dos réplicas: son la misma con otro nombre.

Los siete bancos anteriores lo demuestran con números: `40 ⊆ 61 ⊆ 76` y `49 ⊆ 68`. Cada uno contenía
al anterior, así que un acierto en el segundo era **el mismo acierto** visto otra vez.

## 2 · Las condiciones que debe cumplir

| condición | banco 1 | banco 2 |
| --- | --- | --- |
| tareas | 80 | **80** |
| fuente | generador A | **generador B, distinto** |
| `sello` sha256 | antes de medir | **antes de medir** |
| sello distinto del otro banco | — | **obligatorio** |
| se niega a medir sin sello válido | sí | sí |
| la medición cita el sello | sí | sí |

Las dos últimas filas son las que convierten el sello en una prueba: si el script midiera sin
comprobar el sello, el sello sería decorativo.

## 3 · Lo que este banco permitiría afirmar

Con **dos** bancos ciegos de fuentes distintas:

| bancos | lo que se puede decir |
| --- | --- |
| 0 (hoy) | «medido en un banco no ciego, nivel `manifiesta parcial`» |
| 1 | «medido en un banco ciego» — todavía una sola réplica |
| **2 de fuentes distintas** | **«se replica»** — y el eje puede declararse `manifiesta` si las dos coinciden |

La diferencia entre «medido» y «replicado» es la que separa un resultado de una anécdota, y es lo que
la ronda 82 existe para conseguir.

## 4 · Lo que ninguno de los dos bancos arregla

**No arregla el cuello.** Si la agregación no compone, dos bancos ciegos dirán lo mismo con más
confianza: que el tejido gana 4 de 16. La potencia sube, el efecto no.

Es importante no confundir las dos cosas: **un banco ciego no mejora el sistema, mejora la
afirmación que se puede hacer sobre el sistema.** Y eso es lo que se necesita para que la cifra
signifique algo.

## 5 · El peligro específico de construir el banco 2

Construirlo **después** de ver los resultados del banco 1 invita a elegir tareas donde el tejido lo
hace bien. Contra eso:

- El banco se sella **antes** de medir, y el sello va a un fichero que el script de medición no
  escribe.
- Las tareas se seleccionan por criterio de **cobertura de categorías**, no por dificultad observada.
- Si un eje sale `manifiesta` en el banco 1 y `no manifiesta` en el 2, la lectura es **`fragil`**, no
  «el banco 2 está mal».

## 6 · Cómo se comprobará el día que exista

```bash
.venv/Scripts/python.exe scripts/check-rules.py --solo-bancos-ciegos
jq '.sello' examples/ciego-1-v82.json examples/ciego-2-v82.json   # distintos
jq '.fuente' examples/ciego-1-v82.json examples/ciego-2-v82.json  # distintos
```
