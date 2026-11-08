# Control negativo · coherencia

> **Real:** **0,3750**. **Azar:** **0,5208**. **Desenlace: `efecto real (negativo)`** — el tejido
> aprovecha **menos** que elegir al azar.
>
> Banco: [`ciego-1-v82.json`](../../../examples/ciego-1-v82.json) · sello `a64c19bf…` · 80 tareas.
> Regla: **R92** · [ADR 0122](../../adr/0122-negative-control-v82.md).

## 1 · El supuesto que el eje hace

> *«De las células que el tejido consulta, una fracción acaba en la respuesta porque el tejido
> **elige bien**. Si eligiera al azar, aprovecharía menos.»*

## 2 · Cómo se destruye

**Sortear cuántas de las consultadas acaban en la respuesta.** El reparto de consultas no cambia
(siguen siendo 3 de 6 por tarea); lo que se sortea es el aprovechamiento.

El azar de `randint(0, consultadas)` tiene media $1{,}5 / 3 = 0{,}5$, que es la referencia.

## 3 · Las cifras

| | valor |
| --- | ---: |
| aprovechamiento real | **0,3750** (90 de 240) |
| aprovechamiento al azar | **0,5208** |
| distancia | **−0,1458** |
| **desenlace** | **`efecto real (negativo)`** |

## 4 · La lectura, que es la más incómoda de la ronda

$$\text{real} = 0{,}3750 \;<\; \text{azar} = 0{,}5208$$

**El tejido aprovecha menos consultas que tirar un dado.** Consulta tres células por tarea y descarta
más de lo que descartaría una elección aleatoria.

Eso **no** es un artefacto del eje. Un eje que coincide con el azar no mide nada; un eje que se
aparta **mide**, y apartarse hacia abajo es un hallazgo sobre el sistema, no un defecto del
instrumento. Por eso el desenlace se llama `efecto real (negativo)` y el eje **entra en la fórmula
con su valor bajo**: resta capacidad, que es lo que debe hacer.

### El cuello, con nombre

**Agregación por mayoría.** Cuando dos de las tres células coinciden, el tejido elige esa respuesta y
**descarta la tercera aunque sea la correcta**. Ese descarte es lo que hunde el aprovechamiento por
debajo del azar: no elige mal entre las disponibles, elige **dejando fuera** la que no vota con la
mayoría.

## 5 · El cambio de denominador, y por qué

La ronda 81 publicaba `consultadas / disponible` = 3/6 = **0,5000** como la cifra de R80. Es una
**constante de diseño**: no depende del banco ni del sistema, y su control negativo lo demostró
—barajar no la movía nunca.

**Una constante no puede ser el estado de un eje.** El estado pasa a `usadas / consultadas`. La cifra
de R80 se sigue publicando en `valores`, pero no como estado.

## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-ejes-v82.py
jq '.ejes.coherencia' examples/control-negativo-v82.json
```
