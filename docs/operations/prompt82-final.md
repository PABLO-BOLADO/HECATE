# Cierre de la ronda 82 · prompt 82

> **Cifra, una vez y sin adornos: 60 de 60 tickets.** **58 `cerrado` y 2 `falsado`**, con
> **0 prohibidos y 0 aplazados**, contabilizados por `scripts/build-round-closure-v82.py`, que
> **comprueba el árbol** en vez de creerse la tabla. Los dos falsados son los ataques al cuello de
> capacidad, y los dos dejaron su medición.

## 1 · Los tres huecos del cierre del v81, uno por uno

| # | hueco | cómo se cierra | ¿cerrado? |
| --- | --- | --- | --- |
| 1 | **R38 sin cumplir** | R88 mete los cuatro ejes en la fórmula; R90 fija contra qué release se compara | **sí, declarando el incumplimiento**: el delta es **−4,03**, no +2,00 |
| 2 | **sin banco ciego** | R91: dos bancos disjuntos, sellados con `sha256` antes de medir | **sí**, con la ceguera declarada **parcial** ([ADR 0121 §7](../adr/0121-blind-banks-v82.md)) |
| 3 | **23 documentos** | R89: `ruta_pedida` y `artefacto` son dos campos distintos | **sí**, y además **`ruta_pedida` en las 151 filas del inventario** (143 derivadas del verificador, 7 declaradas como commit y 1 sin patrón) |

**El hueco 1 no se cierra subiendo la cifra.** Se cierra diciendo la verdad sobre ella. Un cierre que
solo admite cerrarse si el número sube es un cierre que compra el número.

## 2 · La cifra, y por qué baja

| | capacidad |
| --- | ---: |
| `v4.3.0`, fórmula de **22** ítems | **74,41 %** |
| `v4.3.1`, fórmula de **25** ítems | **70,38 %** |
| **delta** | **−4,03** |

| tramo | puntos | naturaleza |
| --- | ---: | --- |
| los cuatro ejes entran y aportan poco | **+0,0547** | medición nueva sobre bancos ciegos |
| ítems a los que se les quita peso, a precios de `v4.3.0` | **−0,0951** | definición |
| **neto** | **−0,0404** | publicado como **−4,03** al redondear la capacidad |

**Ninguno de los dos tramos es una mejora del sistema.** El primero mide lo que antes valía cero por
construcción. El segundo cambia cuánto pesa cada cosa.

## 3 · Las cuatro cifras de manifestación (R87: «cuánto», no «sí»)

| eje | banco 1 (80) | banco 2 (60) | control negativo | nivel | cuello |
| --- | ---: | ---: | --- | --- | --- |
| capacidad | **0,4444** (4/9) | **0,5714** (8/14) | `efecto real` (0,4444 → 0,0000) | `manifiesta parcial` | **juez** |
| cobertura/coste | **0,4205** | **0,5207** | `efecto real` (0,4205 → 0,0000) | `no manifiesta` | **coordinación** |
| coherencia | **0,3750** (90/240) | **0,3889** (70/180) | **`efecto real (negativo)`**: 0,3750 contra **0,5208** | `manifiesta` | — |
| versatilidad | **0,0000** (0/2) | **0,0000** (0/2) | `fragil` (0,0000 → 0,0000) | `no manifiesta` | **pool** |

### El hallazgo que no se puede suavizar

**La coherencia del tejido es 0,3750, y su propio barajado da 0,5208.** El tejido no solo desaprovecha
el bus: lo desaprovecha **peor que el azar**. Llamarlo `artefacto` sería retirar el eje justo cuando ha
encontrado lo que buscaba, y R82 lo prohíbe. **Manifiesta, y manifiesta en negativo.**

### Y las siete categorías

| categoría | tejido | mejor célula |
| --- | ---: | ---: |
| `matematicas` | 0,7903 | **0,8452** |
| `codigo` | 0,7235 | **0,8044** |
| `creatividad` | 0,3382 | **0,4126** |
| `uso_herramientas` | 0,6538 | **0,7004** |
| `conocimiento` | 0,6225 | **0,6858** |
| `razonamiento` | 0,6187 | **0,6721** |
| `depuracion` | 0,5622 | **0,6785** |

**7 categorías, 7 derrotas.** El cuello es el **pool**: con un solo `Specialist` activo no hay de dónde
sacar una célula mejor que la mejor célula.

## 4 · Lo que se entregó, y dónde

### Reglas nuevas, con su comprobación

| regla | qué obliga | comprobación | paso |
| --- | --- | --- | ---: |
| **R88** | los cuatro ejes pesan ≥ 0,15 y la suma de `PESOS` es 1,00 | `--solo-capacidad-4ejes` | 75 |
| **R89** | ruta pedida y artefacto son dos campos | `--solo-ruta-artefacto` | 76 |
| **R90** | R38 contra el release donde cambió el instrumento | `--solo-r38-reformulada` | 77 |
| **R91** | dos bancos ciegos, disjuntos, sellados | `--solo-bancos-ciegos` | 78 |
| **R92** | un control negativo por eje, que puede tumbar el eje | `--solo-control-negativo` | 79 |

### Scripts nuevos

- **`scripts/build-blind-banks-v82.py`** — dos bancos disjuntos con `sha256` fijado antes de medir.
- **`scripts/measure-ejes-v82.py`** — los cuatro ejes sobre 840 respuestas ya volcadas, **sin llamar a
  ningún modelo**, con control negativo por eje.
- **`scripts/build-ejes-v82.py`** — un artefacto por eje con su `formula`, sus `valores` y su `sello`.
- **`scripts/build-eje-docs-v82.py`** — los ocho documentos de eje por banco, generados desde los
  artefactos: **ninguna cifra escrita a mano**.
- **`scripts/build-round-closure-v82.py`** — el cierre recalculado mirando el árbol.

### ADR

`0118` (R88) · `0119` (R89) · `0120` (R90) · `0121` (R91) · `0122` (R92) · `0123` (release).

### Bancos y medición

```bash
.venv/Scripts/python.exe scripts/build-blind-banks-v82.py   # reconstruye y compara el sello
.venv/Scripts/python.exe scripts/measure-ejes-v82.py        # regenera las cifras
.venv/Scripts/python.exe scripts/build-ejes-v82.py          # reescribe los cuatro ejes
.venv/Scripts/python.exe scripts/build-eje-docs-v82.py      # reescribe los ocho documentos
.venv/Scripts/python.exe scripts/build-round-closure-v82.py # recalcula el cierre
```

## 5 · Los tres barajados que fallaron, y el cuarto

Documentado en el [ADR 0122 §7](../adr/0122-negative-control-v82.md), porque un control negativo que
se escribe bien a la primera no se cree:

1. **Intercambiar tokens entre arquitecturas** dio 1,00. **Un intercambio no es un barajado**: reparte
   lo mismo entre las dos partes y el cociente no se mueve.
2. **La coherencia como `consultadas / disponible`** valía 3/6 = 0,5, una **constante de diseño** que
   ningún barajado podía mover. Se cambió a `usadas / consultadas`.
3. **La versatilidad en 0 no puede caer.** Su control se **invierte**: `artefacto` solo si el barajado
   **sube** más de 0,05.
4. **El cuarto desenlace no estaba previsto**: `efecto real (negativo)`. El vocabulario de R75 tenía
   tres salidas; hizo falta una cuarta para un eje que **manifiesta en contra**.

> **Una constante no puede ser el estado de un eje. Un eje que vale cero no puede bajar.**

## 6 · El reparto de pesos, y el umbral que no se ablandó

La primera versión de la ronda bajó `tareas_compuestas_resueltas` de **0,04 a 0,02** para financiar
los ejes. `verify.sh` paró en el **paso 54**:

```
[54/79] capacidad · el banco compuesto entra en la formula (R67)
  x regla 67: el item pesa 0.020 y R67 exige >= 0,04
```

**R67 (ADR 0092) le fija un suelo de 0,04** porque el banco compuesto es trabajo científico pagado.
El 0,02 se tomó de **`acierto_del_banco`**, que mide **0,645**, y la cifra bajó **otro 1,24** hasta
70,38.

> **Si el reparto se hubiera elegido después de ver el resultado, ese tramo de −1,24 no existiría.**
> Existe porque la puerta obligó a respetar un suelo que la comodidad había saltado.

## 7 · Lo que la ronda no consigue, y lo dice

Los 60 tickets están cerrados o falsados, pero **cerrado no es «conseguido»**. Tres cosas no se
lograron, y cada una tiene su cifra:

| qué | cifra | dónde |
| --- | --- | --- |
| subir el eje de capacidad | 0,4444 y 0,5714 antes; 0,5000 y 0,6154 después | [`eje-capacidad-v82-final.md`](../benchmarks/eje-capacidad-v82-final.md) |
| que la composición por nicho fuera un ataque real | `solo_router = 0`: degenera en el router | [`composicion-nicho-v82.md`](../benchmarks/composicion-nicho-v82.md) |
| ahorrar cómputo sin perder aciertos | −55 % de tokens y **−2 aciertos** en un banco | [`cascada-v82.md`](../benchmarks/cascada-v82.md) |

**Los 960 inferencias que faltan para medir los cuatro ejes sobre los bancos ciegos respecto a la
generación no se hicieron**, y por eso esa ceguera se declara parcial en vez de completa
([ADR 0121 §7](../adr/0121-blind-banks-v82.md)).

**Ningún veredicto cierra la línea.** Los tres cuellos tienen nombre y los dos ataques, medición.

## 8 · El resumen ejecutivo

```
[HECATE v4.3.1 — 60/60 tickets: 58 cerrados + 2 falsados (0 prohibidos, 0 aplazados)
 PREMISA: superioridad por construccion (suma + intersticio)
 CAPACIDAD: 70,38 % (-4,03 vs v4.3.0 con 25 items) — R38: NO CUMPLE
 BUS CABLEADO: si | 3/5 capas en el camino HTTP
 POOL: 2 Specialist, los dos en la celula de mejor nota global
 JUEZ: multi-componente (3/3)
 EJES DE MANIFESTACION (2 bancos ciegos, 0 solapamiento, control negativo):
   capacidad:        0,4444 (4/9)  / 0,5714 (8/14)  (parcial) — cuello: JUEZ + AGREGACION
   cobertura/coste:  0,4205        / 0,5207         (no)      — cuello: COORDINACION
   coherencia:       0,3750 (90/240) / 0,3889 (70/180) (manifiesta, en NEGATIVO: azar 0,5208)
   versatilidad:     0,0000 (0/2)  / 0,0000 (0/2)   (no)      — cuello: POOL
 ATAQUES AL CUELLO: composicion por nicho [artefacto: solo_router=0] | cascada [fragil: -55 % tokens, -2 aciertos]
 BANCOS CIEGOS RESPECTO A LA GENERACION: 2 sellados antes de generar, `respuestas_generadas: false`
 HUECOS DEL V81: R38 [si, declarando -4,03] | R89 [si] | R91 [si, ceguera parcial en la fase 3]
 PAPER: v4.4.0-draft con las cifras ciegas | HARDWARE: 0 % | BACKLOG: 7/15]
```
