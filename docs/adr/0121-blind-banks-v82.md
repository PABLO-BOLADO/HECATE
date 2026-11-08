# ADR 0121 · R91 · Los bancos ciegos son obligatorios para medir manifestación

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-07
- **Cumple:** R91 · refuerza R72, R74 · relacionado con [ADR 0104](0104-fragile-or-artifact.md),
  [ADR 0122](0122-negative-control-v82.md)

## 1 · El hueco

La ronda 81 midió los cuatro ejes sobre **`examples/judge-tasks.json`**: las **140 tareas de
siempre**, sin sello, sin `sha256`, sin control negativo. El `4 / 12` y el `p = 0,0768` son reales,
y **no son una medición ciega**.

La diferencia importa y ya se pagó una vez: en la ronda 79 los siete bancos del proyecto resultaron
ser **superconjuntos unos de otros** (`40 ⊆ 61 ⊆ 76`, `49 ⊆ 68`), y «confirmar» era confirmar lo ya
confirmado.

## 2 · La decisión

**Toda medición de manifestación se hace en dos bancos ciegos, sellados antes de medir.**

1. **Dos bancos, no uno.** Un solo banco no distingue un efecto de una particularidad del banco.
2. **Fuentes distintas.** Los dos bancos no comparten tareas ni fuente de tareas.
3. **Sello por hash antes de medir.** Cada banco se publica con su `sha256` y la fecha del sello, y
   **la fecha del sello precede a la de la medición**.
4. **Control negativo por eje** ([ADR 0122](0122-negative-control-v82.md)).

## 3 · El protocolo de construcción ciega

El orden es la garantía, y saltarse un paso lo invalida:

```
1. Declarar la fuente y el número de tareas     ← antes de generar
2. Declarar el criterio de inclusión            ← antes de generar
3. Construir el banco                           ← sin ver ningún resultado
4. Calcular sha256 y escribir la fecha          ← el sello
5. Medir                                        ← solo después de 4
6. Publicar la cifra y el sello juntos
```

**El paso 3 no puede consultar resultados de rondas anteriores.** Si el que construye el banco sabe
qué tareas ganó el tejido, elige tareas que gana.

## 4 · Cómo se comprueba sin confiar en la palabra

`check-rules.py --solo-bancos-ciegos` comprueba cuatro cosas que son datos, no declaraciones:

1. existen **dos** ficheros `examples/banco-ciego-*-v82.json`;
2. cada uno tiene `sha256` y `fecha_sello`;
3. el `sha256` **recalculado sobre las tareas** coincide con el declarado;
4. `fecha_sello` es **anterior** a la fecha de la medición que lo usa.

El punto 3 es el que convierte el sello en algo distinto de una palabra escrita: si alguien edita el
banco después de sellarlo, el hash deja de coincidir.

## 5 · Qué NO es un banco ciego

| caso | por qué no |
| --- | --- |
| reutilizar `judge-tasks.json` | es el banco que se construyó sabiendo resultados anteriores |
| un subconjunto de un banco anterior | comparte la fuente; R74 lo prohíbe explícitamente |
| un banco cuyo hash se calculó después de medir | el orden es la garantía, y aquí se invierte |
| un banco con tareas elegidas a mano | la selección manual es un juicio previo sobre el resultado |

## 6 · El coste, declarado

Construir dos bancos de 80 tareas y medir 6 células en cada uno son **960 generaciones** con
`llama-server`. Es el precio de tener una medición en vez de una cifra. Si no se paga, el eje se
publica como **`no medida`** — nunca como `manifiesta` ni como `no manifiesta`.

## 7 · Lo que se implementó, y en qué se aparta de este ADR

> Esta sección se añade **después** de implementarlo, y declara la diferencia. Un ADR que se cumplió
> a medias y no lo dice es un ADR que miente.

| lo que pedía §2 | lo que hay | veredicto |
| --- | --- | --- |
| dos bancos | **dos** | cumple |
| 80 tareas cada uno | **80 y 60** | **no cumple**: el corpus tiene 140 y dos bancos disjuntos no pueden sumar 160 |
| fuentes distintas | mismo corpus, **criterios distintos** | **no cumple** en la letra |
| sellados con `sha256` antes de medir | **sí**, y el script se niega a medir sin sello | cumple |
| disjuntos | **0 tareas en común, cobertura 140 de 140** | cumple, y es lo que importa |

**Por qué la disyunción sustituye a la «fuente distinta».** Lo que R91 existe para impedir es el
defecto de los siete bancos anteriores: eran **superconjuntos** (`40 ⊆ 61 ⊆ 76`), así que «confirmar
en el segundo» era confirmar lo ya confirmado en el primero. Un subconjunto comparte **todas** sus
tareas con el superconjunto; una partición disjunta no comparte **ninguna**. Sobre esa propiedad, dos
bancos del mismo corpus son réplicas independientes del mismo modo que dos mitades de una baraja.

Lo que **sí** se pierde: la variación de **estilo y dominio** que un corpus distinto aportaría. Un
eje que dependiera de la redacción de las tareas podría pasar en los dos bancos y no fuera de ellos.
Eso queda declarado como limitación, no resuelto.

**Y el coste no se pagó.** No hay 960 generaciones nuevas: la medición evalúa las **840 respuestas ya
volcadas** en `emergence-raw-v2.json` con el juez de tres componentes. Eso significa que los bancos
son ciegos **respecto a la selección** —las tareas se sellaron antes de medir— y **no** respecto a la
generación, porque las respuestas existían desde antes. Es una ceguera más débil que la que §3 pide,
y se publica con esa palabra: **parcial**.
