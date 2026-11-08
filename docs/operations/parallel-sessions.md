# Dos sesiones a la vez · qué se comparte y qué no

> Ronda 88, T18. R127 cambió la cadencia del push (uno por fase, no uno por ticket) y eso hace que
> el árbol de trabajo esté **más** tiempo sin publicar: de 25–45 h por ronda a seis esperas. La
> pregunta deja de ser «¿cuánto tarda la puerta?» y pasa a ser «¿cuántas sesiones caben?».
>
> Este documento no mide velocidad: mide **qué se rompe** cuando dos sesiones comparten máquina.

## Lo que se comparte, y lo que no

| recurso | ruta | ¿se puede compartir? | qué pasa si dos sesiones lo usan |
| --- | --- | --- | --- |
| repositorio real | `C:/Users/josep/Projects/hecate-git` | **sí, es lo normal** | git serializa por `index.lock`; dos `commit` a la vez → uno falla |
| árbol de trabajo | `…/Escritorio/HECATE` | **no** | los dos escriben los mismos ficheros; R122 deja de proteger nada |
| worktree de la puerta | `C:/Users/josep/Projects/hecate-gate-worktree` | **no** | `reset --hard` de una sesión mueve el sujeto de la otra a mitad de gate |
| `.venv` | `…/HECATE/.venv` (junction) | sí, **sólo lectura** | dos `pytest` a la vez comparten intérprete; no comparten estado |
| `CARGO_TARGET_DIR` | `C:/Users/josep/Projects/hecate-target` | sí | cargo toma el lock del directorio: la segunda sesión **espera**, no falla |
| índice de git | `…/hecate-git/index` | sí | `git add` concurrente corrompe el índice: no se hace |
| remoto (`origin/main`) | GitHub | **sí, con candado** | el segundo push falla con `cannot lock ref` |

**La regla que sale de la tabla:** se comparte lo que es de sólo lectura (`.venv`, `target`,
objetos de git) y se separa lo que se escribe (árbol, worktree, índice, remoto).

## Cómo se separa el árbol

Cada sesión exporta su propio worktree. No hay que tocar el script:

```bash
# sesión A
HECATE_WORKTREE=/c/Users/josep/Projects/hecate-wt-a bash scripts/gate-worktree.sh --check

# sesión B
HECATE_WORKTREE=/c/Users/josep/Projects/hecate-wt-b bash scripts/gate-worktree.sh --check
```

El worktree vive **fuera de OneDrive** por el mismo motivo que el `gitdir`: OneDrive ya ha
reemplazado el puntero `.git` tres veces, y un worktree dentro de la carpeta sincronizada hereda
ese fallo. El script lo deriva de `git rev-parse --git-common-dir` en vez de escribirlo a mano,
así que sigue sirviendo si el repositorio se muda.

## Cómo se separa el push

`scripts/push-lock.sh` toma el candado con `mkdir` (atómico en Windows y en Linux, a diferencia de
`flock`, que no existe en Git Bash de Windows). El segundo intento **espera**; no falla.

```bash
bash scripts/push-lock.sh -- bash scripts/gate-worktree.sh --push
```

Y espera en vez de fallar por una razón concreta: **un segundo push que falla se reintenta a mano
sin volver a pasar la puerta**, y ese es el atajo que R109 prohíbe. Esperar cuesta minutos;
reintentar cuesta la garantía.

El candado detecta el huérfano: si el PID del fichero ya no existe, lo retira y sigue. Sin eso, un
`Ctrl-C` deja el candado puesto para siempre y la siguiente sesión se queda esperando a un proceso
muerto.

## El caso que sí se rompe aunque todo esté bien separado

Dos gates simultáneos **pasan**, pero los pasos de latencia no:

- `tests/python/test_tokenizador_guiado.py` mide tiempo de pared; con otro proceso comiendo CPU, el
  resultado sube y el umbral relativo de R9 lo puede marcar como flaky.
- Los pasos de `ttft` del plano de control tienen una **Δ mínima detectable de 30,4 ms**
  ([ADR 0097](../adr/0097-latency-resolution-ceiling.md)). Dos sesiones a la vez mueven el reloj más
  que eso, así que **una medición de latencia no se hace con la máquina ocupada**.

De ahí la separación de carriles, que es lo que R127 compra: mientras la puerta de la fase corre,
la otra sesión **escribe documentos y ADRs**, no mide latencia ni lanza generaciones.

## Qué no se hace

- **Dos `git add` a la vez.** El índice es uno. Se serializa con el candado del push, no con suerte.
- **Verificar desde el árbol de trabajo «porque va más rápido».** Es exactamente lo que R122 cierra:
  el verde certificaría un contenido que no es el que se publica.
- **Compartir worktree entre dos sesiones.** El `reset --hard` de una mueve el sujeto de la otra a
  mitad de gate, y el resultado es un verde sobre un commit que nadie pidió.
- **Lanzar las 360 generaciones con la puerta en marcha.** Es el error que la fase 1 existe para
  evitar: la fase 2 no empieza hasta que la fase 1 está cerrada.
