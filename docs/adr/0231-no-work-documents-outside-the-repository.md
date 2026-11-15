# ADR 0231 · R177 · Ningún documento de trabajo vive fuera del repositorio sin declararse

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-15
- **Reglas**: R2, R4, R27, R109, R123, R177
- **Ticket**: ronda 98, entre la fase 1 y la fase 2

## 1 · El defecto, y no fue de un agente

La ronda 98 escribió documentos de trabajo en `C:\tmp` y los commiteó desde allí. Al
investigarlo no apareció un descuido aislado: apareció que **el repositorio lo mandaba**.

| dónde | qué decía |
| --- | --- |
| `scripts/install-hooks.sh:133` | `git commit -F /c/tmp/msg.txt -- <rutas>`, como la forma correcta de commitear |
| `scripts/traspaso-v93.py:24` | `RESPALDO = pathlib.Path("c:/tmp/ledger-v93-respaldo.json")` |
| `scripts/measure-banco-sellado.py:61` | un volcado de prueba «a `/c/tmp`», citado como la causa de un traceback |

Un agente que lee el repositorio copia lo que el repositorio dice. Si el repositorio enseña a
escribir fuera, escribir fuera es lo que hará — y lo hizo. **Ninguna de las 176 reglas lo miraba.**

## 2 · Por qué eso es caro, con el número

`C:\tmp` es un directorio de borrado rápido: no está versionado, no está en ninguna copia, y
`Remove-Item -Force` **no pasa por la Papelera**. En la ronda 98 se borraron 2 700 ficheros de ahí;
entre ellos había **15 documentos de registro** (5 ADR y 10 documentos de operación) que solo
existían en ese directorio. Se salvaron porque se copiaron a un commit antes del borrado, y ese
commit sobrevivió por el reflog — **no por un control**.

El coste de no tener la regla fue de **15 documentos a un `git gc` de distancia de desaparecer**.

## 3 · La regla

**R177 · Ningún documento de trabajo vive fuera del repositorio sin declararse, y el directorio de
borrado rápido de la raíz está prohibido.**

Obliga a tres cosas:

1. **Toda ruta externa se declara con su motivo escrito** en
   `examples/rutas-fuera-del-repo.json`. Una lista blanca sin razones es una lista blanca que crece
   sola.
2. **Ninguna ruta bajo el directorio de borrado rápido** (`C:/tmp`, `/c/tmp`, y su forma de Git
   Bash). Para un mensaje de commit se usa `%TEMP%`; para un documento, el repositorio.
3. **Toda ruta absoluta de `scripts/` y `tools/` está declarada o vive dentro del repositorio.** Una
   ruta nueva sin declarar pone la puerta en rojo, y declararla obliga a escribir por qué.

## 4 · Las rutas que sí viven fuera, y por qué

Once prefijos, cada uno con su motivo en el artefacto. Los cinco que importan:

| prefijo | tipo | por qué no puede vivir dentro |
| --- | --- | --- |
| `C:/Users/josep/Projects/hecate-git` | gitdir | `.git` en el árbol es un puntero de 42 B: OneDrive corrompe un `.git` que vive dentro |
| `C:/Users/josep/Projects/hecate-target` | compilación | 401 GB de artefactos; dentro, OneDrive los sincroniza y el árbol se llena |
| `C:/Users/josep/Projects/hecate-gate-worktree` | la puerta | el worktree sobre el commit es el sujeto que se verifica (R122), no el árbol de trabajo |
| `C:/Users/josep/Projects/hecate-caches` | cachés | 8 835 ficheros que cambian en cada lint y cada test: el churn que ya corrompió el árbol |
| `C:/hecate-engines` | motor y modelos | es la procedencia de las cifras publicadas de latencia y tokens |

**`C:/Users/josep/AppData/Local/Temp` también está declarada**, y es la respuesta a «¿y dónde escribo
un mensaje de commit?». Es temporal del sistema: se limpia solo y **no se sincroniza a ninguna
nube**. Sustituye al directorio de borrado rápido, que no se limpia solo ni está versionado.

## 5 · Lo que este ADR no resuelve

- **No comprueba lo que un script escribe en ejecución.** Eso lo diría un seguimiento de procesos,
  no un `grep`. Comprueba lo que **declara**, que es lo que se copia de una ronda a la siguiente.
- **No prohíbe nombrar rutas externas**: prohíbe nombrarlas **sin motivo escrito**. La lista se
  puede ampliar; ampliarla cuesta una línea de razón.
- **No recupera lo que ya se perdió** de `C:\tmp`: los 1 098 ficheros intermedios no están en la
  Papelera. Los 15 de registro sí, porque estaban en un commit.

## 6 · Verificación

`python scripts/check-rules.py --solo-fuera-del-repo`, paso **155** de la puerta.

**Se vio fallar antes de confiar en ella.** Inyectando `SALIDA = "C:/tmp/documento-de-trabajo.md"`
en `scripts/todas-las-reglas.py`:

```text
x regla 177: un script nombra una ruta fuera del repositorio sin declararla
    `C:/tmp/documento-de-trabajo.md` esta en una ruta PROHIBIDA y aparece en scripts/todas-las-reglas.py (R177.2)
```

El fichero se restauró **byte a byte** (`sha256` idéntico antes y después). Y en la primera corrida
la regla cazó, sola, los tres defectos reales que la motivaron: las dos referencias del repositorio y
el comentario de la sonda.

## 7 · Condición de reapertura

Se reabre si aparece una ruta externa que **no se puede declarar** (por ejemplo, porque el nombre
del usuario cambia entre máquinas y el prefijo deja de casar). En ese caso la lista pasa a admitir
patrones, y el ADR dirá qué patrón y por qué — no se relaja a un comodín general.
