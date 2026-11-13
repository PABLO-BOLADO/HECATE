# Cierre de la fase 0 · ronda 94

- **Ronda:** 94 · **Fase:** 0 · **Tickets:** T1–T6
- **Presupuesto:** **0 generaciones** declaradas · **0 ejecutadas**. La fase lee el árbol.
- **Reglas:** R5, R12, R72, R127, R132, R133 · **ADR:** ninguno (no hay decisión que tomar)

## 1 · Qué se cierra

| ticket | estado | artefacto | qué se cierra |
| --- | --- | --- | --- |
| **T1** | cerrado | [prompt94-baseline.md](prompt94-baseline.md) | las **ocho** comprobaciones de base cuadran con el árbol |
| **T2** | cerrado | rounds/v94/ledger.json | **10 fases · 84 tickets · 0/84** hechos |
| **T3** | cerrado | [reglas-p94.md](reglas-p94.md) | **70** gobiernan · **111** citadas · **158** es techo de numeración |
| **T4** | cerrado | [prompt94-baseline.md](prompt94-baseline.md) | siete predicciones y sello **recalculable** |
| **T5** | cerrado | [fase-0-closures-v94.md](fase-0-closures-v94.md) | preflight verde en **14 439 ms** |
| **T6** | cerrado | [fase-0-closures-v94.md](fase-0-closures-v94.md) | preflight en **rojo**, `EXIT=1` |

## 2 · T1 · Las ocho comprobaciones, una por una

| qué | el prompt dice | el árbol dice | ¿cuadra? |
| --- | ---: | ---: | :---: |
| `git status --porcelain` | vacío | vacío | sí |
| `version` en `Cargo.toml` | 4.3.11 | **4.3.11** | sí |
| `verify_steps` | 137 | **137** | sí |
| `rust_tests` | 1420 | **1420** | sí |
| `python_tests` | 927 | **927** | sí |
| `adr_count` / `docs_count` | 194 / 846 | **194 / 846** | sí |
| `**CAPACIDAD:**` | 69.07 | **69.07** | sí |
| `docs/adr/0203-release-decision.md` | existe | **existe** | sí |

**Las ocho cuadran**, así que **no se escribe `desacuerdo-p94.md`** y la ronda no se para. La cabecera
del prompt manda parar cuando una cifra **del árbol** no cuadra; ninguna de las ocho falla.

## 3 · T2 · El ledger, y un comando que no existe

`estado-ronda.py` es **de solo lectura y no acepta argumentos**. Su propio docstring lo dice: «No
escribe. No cierra fases. No decide». El §5 del prompt documenta `--iniciar 94 --fases 9 --tickets 84`
y `--hecho T17`, y **ninguna de las dos formas existe**.

El libro se creó igual que en la ronda 93: un generador escribe `rounds/v94/ledger.json` y
`scripts/cierra-fase-v94.py` lo mueve. **Es la misma clase de defecto que H2** —una interfaz que se
documenta y no se ejecuta—, esta vez sobre el propio protocolo de constancia, y queda anotado en el
`nota_hallazgo_ledger` del libro para que no se repita.

**El reparto del prompt tiene un error más:** dice «84 tickets repartidos en **9 fases**» y
`--fases 9`, pero enumera las fases **0 a 9**, que son **diez**, y el calendario del §9 tiene diez
filas. Los rangos suman **84 exactos** (6+4+4+8+14+10+8+10+12+8), así que **gana el árbol**: se usan
10 fases y el desacuerdo queda escrito en `nota_de_conteo`.

## 4 · T3 · «158 reglas» no es un recuento

| número | qué es | cómo se obtiene |
| ---: | --- | --- |
| **158** | techo de **numeración** (la más alta) | `sort -u -V \| tail` |
| **111** | identificadores `R<n>` **citados** en `check-rules.py`, con comentarios | `\bR(\d+)\b` |
| **70** | comprobaciones que la **puerta ejecuta** de verdad | `--solo-<flag>` en `verify.sh` |

**Solo el tercero es un recuento.** Decir «las 158 reglas» y comprobar 70 es publicar una cifra que no
se lee; está desarrollado en [`reglas-p94.md`](reglas-p94.md), que lista las 70 banderas una por una y
cruza las **49** que el §3 del prompt cita contra las **111** que existen.

De las 49 citadas, **44 existen** y **5 no tienen bandera propia** (R2, R4, R5, R109, R110 se comprueban
por el propio `verify.sh`, sin bandera con nombre). Las cuatro nuevas —R159 a R162— **se escriben con
comprobación en esta ronda** (T12, T18, T40, T70). Una regla sin comprobación no se añade.

## 5 · T4 · El sello, y por qué el banco se sella aquí

| qué | valor |
| --- | --- |
| `sha256` del baseline **sin la sección del sello** | `17c5e178ce7753199ebe8bca11332eb90b9604f6ec3062034a221fd8392f4872` |
| `sha256` del banco de 140 tareas (compacto) | `6146a9c9e301e3d66deafaebe98830ed187f71ea714d9e3c25549a3f1d85528a` |
| tareas / categorías | **140** / **7** |

**Los dos sellos son recalculables y se comprobaron.** El del baseline se calcula sobre todo el
documento *menos* la sección que lo contiene, y el comando que lo reproduce está publicado dentro del
propio documento: se ejecutó y devolvió el mismo valor. Un sello que se calcula sobre sí mismo no se
puede comprobar nunca, y entonces no sella.

**El banco de 140 tareas se sella en la fase 0 y no en la fase 4**, que es donde T23 lo pide, por un
motivo de orden: T23 vive dentro de la fase que mide, así que sellarlo allí sería sellar **después** de
haber empezado. Se adelanta el sello —que es lo que R72 exige— y la fase 4 lo verifica.

## 6 · T5 y T6 · El preflight, verde y en rojo

| | |
| --- | ---: |
| preflight en verde | **14 439 ms** (criterio < 90 s) |
| preflight con `ruff` roto | **`EXIT=1`**, «PREFLIGHT EN ROJO: 1 comprobacion(es)» |

**El control se vio fallar**, que es lo que la ronda 87 exige para creerse un control.

**Y hubo un falso verde por el camino, que se publica:** el primer intento puso el import sin usar con
un `# noqa: F401` al lado. El preflight salió **verde** y `EXIT=0`. No era un defecto del preflight
—`noqa` es una supresión legítima de ruff— sino un defecto del test: **un `# noqa` sin justificación
abre la puerta desde dentro**, y el «rojo» que yo esperaba no era el que había construido. Se repitió
sin el `noqa` y salió rojo. El intento fallido se queda escrito porque es la lección: *comprobar que un
control falla exige comprobar que el fallo que se ha construido es el que se pretendía.*

## 7 · Lo que la fase 0 deja escrito para el resto de la ronda

1. **Cuatro cifras del prompt no cuadran con el árbol y ninguna es del árbol:** las dos del ledger («9
   fases», `--iniciar`) y las dos de reglas («158 reglas»). Se resuelven con el árbol y se documentan.
2. **H4 está falsado con medición**, no con opinión: `main == origin/main == 9b4b69d` y los dos
   conjuntos de diferencia están vacíos. La ronda 1 lo verifica formalmente y comprueba el `[137/137]`
   del commit de `v4.3.11` (T9).
3. **Los cinco hallazgos siguen en pie** con su medición pegada en el baseline: H1 confirmado con seis
   ítems leyendo el `v92`, H2 confirmado con dos salidas idénticas, H3 confirmado con dos capacidades
   en el mismo fichero.
