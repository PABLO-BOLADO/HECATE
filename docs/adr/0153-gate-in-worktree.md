# ADR 0153 · La puerta corre en un worktree limpio, nunca en el árbol de trabajo

- **Estado**: aceptado
- **Fecha**: 2026-11-08
- **Ronda**: 88
- **Reglas**: R122, R2, R109, R110

## Contexto

El hook `pre-push` empieza así:

```sh
ROOT_DIR="$(git rev-parse --show-toplevel)"
```

y verifica **ese** árbol. Es el árbol de trabajo, el mismo en el que se está escribiendo.

La consecuencia es doble y las dos partes son malas:

1. **Un verde no certifica el commit.** Si alguien edita un `.md`, escribe un test o cambia una cifra
   **mientras la puerta corre** —y con 99 pasos que tardan 25–45 min, es lo normal— los pasos
   posteriores verifican contenido que no es el que se va a publicar. El verde dice «este árbol
   estaba bien en algún momento», no «este commit está bien».
2. **El árbol queda bloqueado.** Con la puerta corriendo durante media hora, escribir en él es
   escribir sobre un blanco móvil. La reacción natural es no escribir, y entonces la puerta, que
   existía para permitir publicar, se convierte en lo que impide trabajar.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · seguir verificando el árbol de trabajo y «no tocar nada mientras corre» | no es una garantía, es una recomendación. Y con seis carriles de trabajo no se cumple |
| **B** · verificar el árbol de trabajo y hacer `git stash` antes de empujar | el stash no cubre lo que se escribe **durante** la puerta, que es el caso real |
| **C** · verificar el commit con `git archive <sha> \| tar -x` en un directorio temporal | funciona, pero pierde el `.git`: media puerta necesita `git` (tags, `ls-remote`, `describe`, el hook) |
| **D** · **worktree de git sobre el commit, reutilizado** | **elegida** |

## La decisión

```sh
git worktree add <ruta> <commit>        # crear
git -C <ruta> reset --hard <commit>     # actualizar en cada uso
PYTHON=<venv real> python scripts/verify.sh
```

Cuatro detalles que se aceptan y se escriben:

1. **El worktree se reutiliza**, no se crea por push. Crear y borrar 10 GB de árbol de compilación
   cada vez costaría más que la propia puerta.
2. **`reset --hard <commit>` es la actualización.** No `pull`, no `checkout`: el worktree tiene que
   ser **exactamente** el commit que se va a publicar, y `reset --hard` es la única orden que lo
   garantiza sin preguntar.
3. **Se pasa `PYTHON` explícito.** El worktree no hereda la junction `.venv` —las junctions viven en
   el árbol principal— así que sin la variable la puerta cae al `python` del PATH, que en esta máquina
   es el lanzador de la Store.
4. **El árbol principal queda libre.** Esa es la mitad del valor: escribir la fase siguiente mientras
   la puerta corre. No cuesta una garantía porque la puerta verifica un árbol **inmóvil**.

## La autoprueba, que es la condición de que esto sirva

No basta con que la puerta pase desde el worktree: hay que demostrar que **ignora** el árbol
principal. `scripts/gate-worktree.sh --autoprueba`:

1. lanza la puerta en el worktree;
2. **edita un `.md` en el árbol principal a mitad**;
3. comprueba que (a) la puerta termina en verde, (b) el push publica el commit **y no la edición**.

Sin el paso 2 esto es una afirmación; con él es una medición.

## Consecuencias

- `scripts/gate-worktree.sh` es el único sitio que lanza la puerta en un push de fase.
- El hook `pre-push` **sigue funcionando** sobre el árbol de trabajo cuando se empuja a mano: R122 no
  lo desactiva, añade el camino bueno. Un push manual desde el árbol sigue siendo válido, solo que
  paga el coste y hereda la debilidad.
- **El tag de release exige puerta completa sobre árbol limpio** (R110), y esa puerta también puede
  correr en el worktree. No hay dos garantías: hay una, ejecutada en un sitio mejor.

## Lo que no se hace

- No se salta ningún paso: los mismos 99 (105 tras esta ronda), en el worktree.
- No se cachea el resultado de un paso entre corridas: un verde cacheado sobre otro commit es el
  defecto que este ADR cierra, con otra ropa.
- No se usa `git stash` como sustituto: no cubre lo que se escribe durante la puerta.
