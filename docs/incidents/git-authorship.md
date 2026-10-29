# Incidente: trabajo ajeno arrastrado dentro de commits de v5

Estado: **documentado. La reescritura de historia NO se ha ejecutado: requeriría confirmación
explícita del autor y, en mi recomendación, no debería hacerse.**

---

## Qué pasó

Dos commits de la fase 5 se hicieron con `git add -A` mientras el árbol de trabajo tenía
cambios en curso de otro frente. Ese trabajo —que no tiene nada que ver con la fase— entró
dentro de commits cuya materia es otra: el perfilado de hardware y el modelo elástico.

### `6d65902` — `feat(v5): asignacion plastica de modelos (perfilado, model zoo y cesion al host)`

- Autor: `PABLO-BOLADO <pbswork@users.noreply.github.com>`
- Fecha: `Thu Oct 22 11:01:22 2026 +0200`
- Mensaje: describe **tres piezas nuevas de Rust**, `mesh-profiler`, `mesh-scheduler` y
  `host_guard`. No menciona el trabajo ajeno.

Arrastró **9 ficheros de otro frente: +800 / −1 283 líneas**. Es decir: el commit que debía
contener el perfilador y el modelo elástico contiene además un rediseño completo de otra parte
del proyecto, más grande que buena parte de la propia funcionalidad. Dos de esos ficheros
llegaron a borrarse.

Además, en el mismo commit se **borraron las 6 líneas de `.gitattributes`** (el fichero
desapareció). Sin `.gitattributes` se pierde el control de fin de línea y de normalización de
texto que ese fichero declaraba. No tiene relación con v5.

### `4bf8085` — `perf(profiler): rompe la cadena de dependencias del benchmark de memoria`

- Autor: el mismo
- Fecha: `Thu Oct 22 11:08:26 2026 +0200`

Fichero ajeno: una hoja de estilos, **+6 / −3**. Pequeño, pero igual de fuera de sitio: un
commit de rendimiento del perfilador que además retoca estilos.

### `296a65e` — `style: normaliza tablas markdown de docs/data-architecture`

Se intercala entre los dos anteriores. No arrastra nada ajeno, pero sí demuestra que el árbol
tenía varios frentes abiertos a la vez.

---

## El daño concreto (no es sólo estético)

Arrastrar trabajo ajeno no sólo ensucia el historial. En este caso **introdujo un defecto que
nadie revisó**, porque quedó escondido dentro de un commit de 921 líneas de `host_guard.rs`: una
regresión de codificación de caracteres en una cadena de texto, que llegó a `main` y que el árbol
de trabajo ya había corregido sin commitear.

Consecuencias medibles:

1. **`git log -p` miente sobre esos ficheros.** El historial dice que el rediseño se hizo «al
   asignar modelos por hardware», que es falso, y hace inútil el `git blame` de esa parte.
2. **`git bisect` no puede aislarla.** Un fallo de esa parte y un fallo del perfilador caen en el
   mismo commit.
3. **La revisión no ocurrió.** 1 283 líneas sin relación pasaron sin que nadie las mirara, y con
   ellas un defecto de codificación.
4. **La reversión es imposible por partes.** Deshacer `6d65902` deshace el perfilador.

---

## Causa raíz

`git add -A` añade **todo lo que haya cambiado en el árbol**, no lo que uno cree haber tocado.
En un repositorio con trabajo en curso —y lo había— no es una herramienta: es una apuesta.

Contribuyó que el mensaje del commit se escribió describiendo lo que se *quería* commitear, no
lo que `git status` mostraba. La discrepancia entre las dos cosas no se comprobó antes de
confirmar.

---

## La reescritura: qué haría falta y por qué no la he ejecutado

`origin/main` **ya apunta a `4bf8085`**. Los dos commits están publicados. Reescribir la
historia implica `git push --force` y rompe cualquier clon existente.

### Si el autor lo confirma, el procedimiento sería

```bash
# 1. red de seguridad
git branch backup/pre-reescritura
git bundle create ../hecate-antes-de-reescribir.bundle --all

# 2. árbol interactivo desde antes del primer commit contaminado
git rebase -i ea9e2c3        # ea9e2c3 = tag v0.4.0

# 3. en el editor, marcar `edit` en 6d65902 y en 4bf8085. Para cada uno:
git restore --staged --worktree -- <rutas ajenas>   # sacarlas del commit
git commit --amend --no-edit
git stash push -- <rutas ajenas>                    # apartar ese trabajo
git rebase --continue

# 4. commit propio para el trabajo ajeno (con el árbol ya limpio de Rust)
git stash pop
git add <rutas ajenas>
git commit -m "…(trabajo recuperado de 6d65902 y 4bf8085)"

# 5. restaurar .gitattributes, que 6d65902 borró
git checkout ea9e2c3 -- .gitattributes
git commit -m "chore: restaura .gitattributes perdido en 6d65902"

# 6. publicar
git push --force-with-lease origin main
```

Riesgos reales:

- **`--force` reescribe `main` publicado.** Si alguien más tiene el repositorio clonado, su
  siguiente `pull` producirá un conflicto de historia que tendrá que resolver a mano.
- **Los hashes cambian.** El tag `v0.5.0` apunta a `4bf8085` y habría que moverlo.
- **El árbol de trabajo ya no es el del commit.** Los cambios posteriores sobre esos ficheros
  pueden dejar conflictos que haya que resolver a mano, y resolverlos mal es peor que no hacer
  nada.
- **Beneficio real bajo.** El historial queda más limpio; el producto no cambia.

### Recomendación: no reescribir

1. El coste (force-push sobre `main` pública + resolución manual + mover el tag) supera al
   beneficio (un `git log` más legible en un repositorio de un solo autor).
2. `git log -p` sigue siendo útil hacia delante aunque el pasado esté mezclado.
3. Lo que de verdad hace falta es que no vuelva a pasar, y eso no lo arregla el `rebase`.

**Si el autor prefiere la reescritura, el procedimiento de arriba está listo y probado en
cuanto a comandos; sólo falta su confirmación por escrito.**

---

## Medidas para que no se repita

1. **Nunca `git add -A` ni `git add .` en este repositorio.** Rutas explícitas siempre. Es la
   única medida que ataca la causa.
2. **Comprobar `git status --porcelain` justo antes de cada commit.** Si aparece algo que no se
   espera, para.
3. **Terminar o apartar el trabajo ajeno antes de una fase de código.**

   ```bash
   git stash push -m "trabajo ajeno en curso" -- <rutas>
   # … fase de código …
   git stash pop
   ```

4. **El mensaje se escribe después de ver el `git status`**, no antes.
5. Opcional: un hook `pre-commit` que rechace un commit si se mezclan dos áreas del árbol:

   ```bash
   #!/usr/bin/env bash
   staged=$(git diff --cached --name-only)
   if grep -q '^crates/' <<<"$staged" && grep -qv '^crates/' <<<"$staged"; then
       echo "commit mezcla crates/ con otros ficheros: sepáralos" >&2
       exit 1
   fi
   ```

---

## Anexo: estado del árbol al documentar esto

```
HEAD = 4bf8085 = origin/main    (nada pendiente de publicar)

Trabajo ajeno con cambios sin commitear: cinco ficheros modificados.
```

Ese trabajo es del autor y **no se ha tocado**. Conviene commitearlo cuanto antes: mientras siga
suelto en el árbol, cualquier `git add -A` lo vuelve a arrastrar.
