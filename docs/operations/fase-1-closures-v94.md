# Cierre de la fase 1 · ronda 94 · H4

- **Ronda:** 94 · **Fase:** 1 · **Tickets:** T7–T10
- **Presupuesto:** **0 generaciones**. La fase lee refs y logs.
- **Reglas:** R14, R103, R109, R110, R122 · **ADR:** **ninguno** (H4 se falsó, no hubo divergencia)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T7** | cerrado | [fase-1-closures-v94.md](fase-1-closures-v94.md) | `main..origin/main` **vacío**; la divergencia era un push en vuelo |
| **T8** | cerrado | [fase-1-closures-v94.md](fase-1-closures-v94.md) | el trabajo de la ronda 93 **está en origin**, y el tag `v4.3.11` también |
| **T9** | cerrado | [fase-1-closures-v94.md](fase-1-closures-v94.md) | la puerta de la ronda 93 acabó en **`[137/137]`** sobre el commit |
| **T10** | falsado | [fase-1-closures-v94.md](fase-1-closures-v94.md) | **no hay ADR** porque no hubo divergencia que documentar |

## 2 · H4, falsado con su medición (R14)

El prompt 94 abre con H4 como «la primera cosa que hay que resolver» y da dos refs distintos:

    refs/heads/main          = 9b4b69d…
    refs/remotes/origin/main = 878f524…

**La medición dice que no había nada que resolver:**

| comprobación | resultado |
| --- | --- |
| `git log --oneline main..origin/main` | **vacío** — nadie reescribió historia |
| `git log --oneline origin/main..main` al abrir la ronda | **vacío** — nada sin empujar |
| `git rev-parse main origin/main` al abrir la ronda | **los dos `9b4b69d`** |
| `git ls-remote --tags origin` | `4923c97… refs/tags/v4.3.11` y `9b4b69d… refs/tags/v4.3.11^{}` |

**El motivo del desacuerdo, y es de secuencia, no de integridad:** el prompt se escribió mientras el
push de la fase 9 de la ronda 93 **seguía en vuelo**. Ese push terminó después, en
`878f524..9b4b69d`, y el tag se publicó a continuación. El ref `origin/main` que el prompt leyó era el
de **antes** de que el push acabara.

**Lo que H4 sí acierta, y se queda escrito:** leer `origin/main` como si fuera inmóvil mientras hay un
push corriendo **da un falso positivo de divergencia**. Y en el sentido contrario es peor: escribir el
acta de una release antes de que su push termine publica una cifra que la puerta todavía no ha
verificado. La ronda 93 lo hizo —el acta de la fase 9 se escribió con el push en marcha— y esta ronda
lo corrige: **el acta se escribe después del `[N/N]`, no antes.**

## 3 · T9 · La puerta de la ronda 93, sobre el commit

| push | log | resultado | qué empujó |
| --- | --- | --- | --- |
| fases 7+8 | `/c/tmp/push93-f78.log` | **`[137/137]`** | `0fa6731..878f524` |
| fase 9 | `/c/tmp/push93-f9b.log` (319 818 B) | **`[137/137]`** | `878f524..9b4b69d` |

**Los dos acabaron en `[137/137]`**, que es lo único que R110 acepta como verde. Y el segundo verificó
el **mismo commit** que después se etiquetó (`9b4b69d`), que es lo que R122 exige.

**El primer push de la fase 9 murió en el paso 4** con `test_el_gate_esta_en_verde_en_el_repositorio`
en rojo: `adrs_huerfanos()` devolvía `['0203-release-decision.md']` porque el ADR de release no estaba
en `docs/adr/README.md`. Se corrigió en `9b4b69d` y el segundo push pasó. **Ese commit es el que lleva
el tag**, así que el tag cubre el árbol que sí pasó la puerta.

## 4 · T10 · Sin ADR, y por qué eso es una decisión y no una omisión

El §6 del prompt pide `docs/adr/0204-base-no-empujada.md` **«solo si T7 encontró commits sin
empujar»**. No los encontró. Escribir un ADR para documentar un problema que no existe sería gastar un
número de ADR en una hipótesis falsada, y R27 reserva los ADR para lo que se abandona o se decide.

**El hallazgo se publica aquí y en el baseline**, que es donde R14 manda publicar una falsación: con su
medición, no con un adjetivo.

## 5 · Lo que la fase 1 deja escrito

1. **`origin/main` no es inmóvil mientras hay un push corriendo.** Cualquier comprobación de divergencia
   tiene que ejecutarse **después** de que el push termine, o miente en las dos direcciones.
2. **El acta de una release se escribe después del `[N/N]`.** La ronda 93 la escribió con el push en
   marcha y esta ronda la cita; ahora queda como regla de trabajo.
3. **El tag `v4.3.11` cubre un commit que pasó la puerta entera**, no el primero que intentó pasar. La
   diferencia entre `9b4b69d` y el commit anterior es una línea de índice de ADR, y esa línea era la
   que separaba «la puerta pasó» de «la puerta no pasó».
