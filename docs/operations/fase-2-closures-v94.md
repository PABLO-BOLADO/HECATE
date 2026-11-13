# Cierre de la fase 2 · ronda 94 · H3

- **Ronda:** 94 · **Fase:** 2 · **Tickets:** T11–T14
- **Presupuesto:** **0 generaciones**.
- **Reglas:** R11, R123, R133, R161 · **ADR:** 0206 (R161, se escribe en la fase 3)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T11** | cerrado | [real-progress.md](real-progress.md) | la línea 1 dice **69,07 %** y deja de mentir 0,84 puntos |
| **T12** | cerrado | scripts/check-rules.py | **R161** con comprobación que gobierna y paso en la puerta |
| **T13** | cerrado | [fase-2-closures-v94.md](fase-2-closures-v94.md) | **`EXIT=1`** con la línea 1 en 68,23: el control sabe fallar |
| **T14** | cerrado | [fase-2-closures-v94.md](fase-2-closures-v94.md) | **22 apariciones revisadas**, 0 falsas, 0 reescritas |

## 2 · H3 · El defecto, y por qué el gate no lo veía

| línea | decía | qué es |
| ---: | --- | --- |
| 1 | `# Capacidad demostrada: 68,23 %` | **el título: lo primero que lee el operador** |
| 15 | `**CAPACIDAD: 69.07**` | lo que comparaba `check_metrics.py` |

**Una ronda entera con dos capacidades en el mismo documento, y la falsa era la del título.** Es el
patrón de la ronda 87 otra vez —un control que existe y no gobierna— aplicado al documento canónico: la
comprobación existía, comparaba, pasaba, y **no miraba la línea que importa**.

## 3 · T12 · R161, y los dos intentos que hicieron falta

La comprobación se escribe con una lección dentro, porque el primer intento acusó a quien no era:

| intento | qué hizo | resultado |
| ---: | --- | --- |
| 1 | comparaba **todo** `NN,NN %` antes del primer `## ` | **18 falsos positivos**: el documento usa `###` para el encabezado, así que «antes del primer `## `» era casi todo el cuerpo |
| 2 | `(?:capacidad demostrada\|CAPACIDAD)` con `IGNORECASE` | **1 falso positivo**: `IGNORECASE` hacía que la alternativa `CAPACIDAD` casara con cualquier «capacidad», y acusó una **cita de la ronda 79** (`74,52 %`) |
| **3** | **dos patrones separados**, y el campo `**CAPACIDAD:` sin ignorar mayúsculas | **verde**, y caza exactamente la línea 1 |

**Lo que el intento 2 enseña y se queda escrito:** `IGNORECASE` sobre una alternancia **no distingue el
caso de cada rama**. Poner una constante literal y una palabra normal en la misma alternancia
insensible a mayúsculas convierte la literal en comodín. El primer rojo que da un control nuevo no
suele ser el defecto que buscabas: es un defecto del control.

**La comprobación no compara el histórico**, y eso es deliberado: `«la ronda 79 baja de 74,52 % a
74,41 %»` es un dato correcto que **no declara** la capacidad de hoy. Compararlo sería el error
contrario —convertir un dato histórico en una discrepancia— y es lo que hizo el intento 1.

## 4 · T13 · El rojo, reproducido

```text
# Capacidad demostrada: 68,23 % — los cuatro ejes, medidos sobre bancos ciegos, ...
EXIT=1
  x regla 161: el documento canonico publica mas de una capacidad
      la linea 1 publica 68,23 % y la cifra canonica es 69.07
reglas en rojo: 1 de 1
```

Se revirtió y el fichero volvió a `69,07 %`. **El control se vio fallar**, que es lo que la ronda 87
exige para creerse un control.

## 5 · T14 · Las 22 apariciones de `68,23`, clasificadas

| dónde | cuántas | ¿falsa? | por qué |
| --- | ---: | :---: | --- |
| documentos fechados de la ronda 92 (`techo-v92`, `tablero-v92`, `hardware-decision-v92`, `items-contrato-v92`) | 9 | **no** | R123: un documento fechado no se reescribe |
| `techo-v93.md` (fila de la serie: ronda 92) | 1 | **no** | es la serie de rondas, y la ronda 92 valía 68,23 |
| `real-progress.md` L17 y L33 | 2 | **no** | citas de serie dentro del cuerpo: «de 68,23 a 69,07» |
| ADR 0197, 0200, 0203 y el índice `docs/adr/README.md` | 6 | **no** | citan la cifra de **su** ronda como parte de la decisión |
| actas y baselines de esta ronda | 4 | **no** | citan el defecto para documentarlo |
| **`real-progress.md` línea 1** | **1** | **sí** | **era el título, y se corrigió en T11** |

**0 reescrituras y 0 marcas `superado_por` nuevas.** El §10 del prompt prohíbe reescribir un documento
fechado, y ninguna de las 21 restantes declara la capacidad vigente: todas dicen «en la ronda N valía
68,23», que sigue siendo cierto.

**El barrido se hizo con el criterio, no con el `grep`:** de las 22, solo una estaba en un documento
**sin versión en el nombre** y **declarando la capacidad de hoy**. Las demás cumplen al menos una de
las dos condiciones que las hacen históricas.

## 6 · El hallazgo que salió al meter R161 en la puerta

Al añadir el paso de R161 a `verify.sh` se ejecutó `todas-las-reglas-v93.py` para comprobar que nada
se rompía, y seguía diciendo **70 reglas**. La razón es que ese script leía solo las banderas
**literales** `--solo-<flag>` del fichero, y las **39** que se invocan por `regla_con_hueco <flag>`
construyen `--solo-$flag` **en tiempo de ejecución**, así que no dejan rastro literal.

| qué | cuántas |
| --- | ---: |
| banderas literales en `verify.sh` | 70 |
| banderas por `regla_con_hueco` | 39 |
| **unión (lo que la puerta invoca de verdad)** | **109** |

**El «las 70 reglas en verde» de la ronda 93 cubría el 64 % de lo que la puerta ejecuta**, y dejaba
fuera precisamente **R149 a R158**, que son las de su propia ronda. Es el mismo defecto que esta ronda
persigue: un comprobador que se declara completo y no lo es.

Se arregló el contador (dos `findall` en vez de uno) y con las 109 en marcha aparecieron **dos rojas**
que nunca se habían ejecutado: `commit-fase` (R128) y `orden-fases` (R131). **Las dos son estado de la
ronda en curso, no defectos** —R131 cuenta 70 tickets `pendiente` y R128 pide la fila de cada fase en el
documento de cadencia, que se escribe en esta misma fase—, y se comprobaron una por una antes de darlas
por buenas.

**Y la ronda 93 hizo bien en no fiarse de su propio verde:** el `[137/137]` de la puerta sí ejecuta las
109, porque `verify.sh` llama a `regla_con_hueco` de verdad. El hueco estaba en el **atajo** que se usa
para no esperar 26 minutos, no en la puerta.

## 7 · Lo que la fase 2 deja escrito

1. **El título de un documento canónico es una cifra que se publica.** Si el gate no lo mira, no está
   comprobado: está escrito.
2. **Un control nuevo se valida contra el defecto que cierra, no contra el primer rojo que da.** Los
   dos primeros intentos de R161 acusaron a dos líneas correctas.
3. **`IGNORECASE` sobre una alternancia** convierte cualquier rama literal en comodín. Es la clase de
   defecto que solo se ve cuando el control se prueba contra un caso que **no** debe fallar.
