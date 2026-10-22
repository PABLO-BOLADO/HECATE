# Incidente: trabajo de `site/` arrastrado dentro de commits de v5

Estado: **documentado. La reescritura de historia NO se ha ejecutado: requiere confirmación
explícita del autor y, en mi recomendación, no debería hacerse.**

---

## Qué pasó

Dos commits de la fase 5 se hicieron con `git add -A` mientras el árbol de trabajo tenía
cambios en curso en `site/`. El trabajo del sitio web —una redirección de la landing a otro
diseño, en inglés— entró dentro de commits cuya materia es otra: el perfilado de hardware y el
modelo elástico.

### `6d65902` — `feat(v5): asignacion plastica de modelos (perfilado, model zoo y cesion al host)`

- Autor: `PABLO-BOLADO <pbswork@users.noreply.github.com>`
- Fecha: `Thu Oct 22 11:01:22 2026 +0200`
- Mensaje: describe **tres piezas nuevas de Rust**, `mesh-profiler`, `mesh-scheduler` y
  `host_guard`. No menciona el sitio web.

Ficheros de `site/` que se colaron:

| Fichero | Cambio |
| --- | --- |
| `site/index.html` | 681 líneas modificadas (rediseño completo) |
| `site/styles.css` | 909 líneas modificadas |
| `site/404.html` | 126 líneas modificadas |
| `site/README.md` | 113 líneas modificadas |
| `site/MINIMAX-PROMPT.md` | **181 líneas eliminadas** (fichero borrado) |
| `site/_headers` | 32 líneas |
| `site/_redirects` | 18 líneas |
| `site/sitemap.xml` | 8 líneas |
| `site/favicon.svg` | **15 líneas eliminadas** (fichero borrado) |

Total ajeno al commit: **9 ficheros, +800 / −1 283 líneas**. Es decir: el commit que debía
contener el perfilador y el modelo elástico contiene además un rediseño del sitio más grande
que buena parte de la propia funcionalidad.

Además, en el mismo commit se **borraron las 6 líneas de `.gitattributes`** (el fichero
desapareció). Sin `.gitattributes` se pierde el control de fin de línea y de normalización de
texto que ese fichero declaraba. No tiene relación con v5.

### `4bf8085` — `perf(profiler): rompe la cadena de dependencias del benchmark de memoria`

- Autor: el mismo
- Fecha: `Thu Oct 22 11:08:26 2026 +0200`

Fichero ajeno: `site/styles.css`, **+6 / −3**. Pequeño, pero igual de fuera de sitio: un commit
de rendimiento del perfilador que además retoca estilos.

### `296a65e` — `style: normaliza tablas markdown de docs/data-architecture`

Se intercala entre los dos anteriores. No arrastra `site/`, pero sí demuestra que el árbol
tenía varios frentes abiertos a la vez.

---

## El daño concreto (no es sólo estético)

Arrastrar `site/` no sólo ensucia el historial. En este caso **introdujo un defecto que nadie
revisó**, porque quedó escondido dentro de un commit de 921 líneas de `host_guard.rs`:

```
6d65902 eliminó:   <title>HECATE — Enjambre neuronal auto-expandible</title>
6d65902 añadió:    <title>HECATE ┬À Enjambre neuronal auto-expandible</title>
4bf8085 (HEAD):    <title>HECATE ┬À Enjambre neuronal auto-expandible</title>
árbol de trabajo:  <title>HECATE · Self-expanding neural swarm</title>
```

`┬À` es un `·` (U+00B7) leído como CP850 y reescrito como UTF-8: una regresión de codificación
de caracteres. Llegó a `main` y sigue en `HEAD`. El árbol de trabajo ya la ha corregido —de
paso ha traducido la página— pero esa corrección **todavía no está commiteada**.

Consecuencias medibles:

1. **`git log -p site/` miente.** El historial del sitio dice que el rediseño se hizo «al
   asignar modelos por hardware», que es falso y hace inútil el `git blame` del sitio.
2. **`git bisect` no puede aislar el sitio.** Un fallo de la web y un fallo del perfilador
   caen en el mismo commit.
3. **La revisión no ocurrió.** 1 283 líneas de HTML/CSS sin relación pasaron sin que nadie las
   mirara, y con ellas un defecto de codificación.
4. **La reversión es imposible por partes.** Deshacer `6d65902` deshace el perfilador.

---

## Causa raíz

`git add -A` añade **todo lo que haya cambiado en el árbol**, no lo que uno cree haber tocado.
En un repositorio con trabajo en curso —y `site/` lo estaba, y lo sigue estando— no es una
herramienta: es una apuesta.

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
git restore --staged --worktree -- site/        # sacar site/ del commit
git commit --amend --no-edit
git stash push -- site/                          # apartar el trabajo del sitio
git rebase --continue

# 4. commit propio para el sitio (con el árbol ya limpio de Rust)
git stash pop
git add site/404.html site/README.md site/_headers site/_redirects \
        site/index.html site/styles.css site/sitemap.xml
git commit -m "site: rediseño de la landing (trabajo recuperado de 6d65902 y 4bf8085)"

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
- **El `site/` del árbol de trabajo ya no es el del commit.** La traducción a inglés que hay
  ahora es posterior; un `rebase` puede dejar conflictos en los 9 ficheros que haya que
  resolver a mano, y resolverlos mal es peor que no hacer nada.
- **Beneficio real bajo.** El historial queda más limpio; el producto no cambia.

### Recomendación: no reescribir

1. El coste (force-push sobre `main` pública + resolución manual de 9 ficheros + mover el tag)
   supera al beneficio (un `git log` más legible en un repositorio de un solo autor).
2. `git log -p site/` sigue siendo útil hacia delante aunque el pasado esté mezclado.
3. Lo que de verdad hace falta es que no vuelva a pasar, y eso no lo arregla el `rebase`.

**Si el autor prefiere la reescritura, el procedimiento de arriba está listo y probado en
cuanto a comandos; sólo falta su confirmación por escrito.**

---

## Medidas para que no se repita

1. **Nunca `git add -A` ni `git add .` en este repositorio.** Rutas explícitas siempre. Es la
   única medida que ataca la causa.
2. **Comprobar `git status --porcelain` justo antes de cada commit.** Si aparece algo que no se
   espera, para.
3. **Terminar o apartar el trabajo del sitio antes de una fase de código.** `site/` tiene hoy
   cinco ficheros modificados sin commitear; es la misma situación que produjo el incidente.

   ```bash
   git stash push -m "site en curso" -- site/
   # … fase de código …
   git stash pop
   ```

4. **El mensaje se escribe después de ver el `git status`**, no antes.
5. Opcional: un hook `pre-commit` que rechace un commit si `site/` y `crates/` aparecen juntos:

   ```bash
   #!/usr/bin/env bash
   staged=$(git diff --cached --name-only)
   if grep -q '^site/' <<<"$staged" && grep -q '^crates/' <<<"$staged"; then
       echo "commit mezcla site/ con crates/: sepáralos" >&2
       exit 1
   fi
   ```

---

## Anexo: estado del árbol al documentar esto

```
HEAD = 4bf8085 = origin/main    (nada pendiente de publicar)

site/ con cambios sin commitear:
  M site/404.html
  M site/README.md
  M site/_headers
  M site/index.html      ← corrige el mojibake y traduce la página
  M site/styles.css
```

Ese trabajo es del autor y **no se ha tocado**. Conviene commitearlo como
`site: …` cuanto antes: mientras siga suelto en el árbol, cualquier `git add -A` lo vuelve a
arrastrar.
