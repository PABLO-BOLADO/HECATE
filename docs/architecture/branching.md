# Estrategia de ramas

> **Nota de la iteración 15 (2026-10-29).** Este documento se escribió en la `v2.1.0` para
> decidir si el sitio debía vivir en una rama aparte. Su conclusión fue que **no**: una rama no
> habría cambiado el fallo de la `v2.0.0`, porque el fallo era etiquetar `HEAD` sin comprobarlo.
> Ese razonamiento sigue en pie y por eso el documento se conserva tal cual.
>
> Lo que sí ha cambiado, y este documento no podía prever, es el resto: el sitio **sí** se ha
> separado, pero en un **repositorio distinto** (`PABLO-BOLADO/HECATE_FORGE_WEB`), no en una rama de
> este. Las referencias a `site/`, `tools/web/` y a las puertas del sitio que aparecen de aquí en
> adelante describen el estado entre la `v2.1.0` y la `v3.1.0`; ya no describen este árbol.
> El criterio de esta casa —medir antes de creer, y no relajar una puerta para ponerla verde—
> está en la sección 7 y sigue siendo el vigente.

Este documento existe porque la `v2.0.0` se publicó mal y hubo que corregirla. Explica qué
pasó, por qué la causa no era la que parecía, y qué se hizo para que no vuelva a pasar.

## 1. Qué pasó

Entre el commit de release y la creación de la etiqueta se colaron tres commits del sitio web,
hechos por otro proceso sobre el mismo árbol de trabajo:

```
ecfb03e  site(...)        <- HEAD cuando se puso la etiqueta
09cd11b  site(...)
82b5cb4  site(...)
d9b40db  release: v2.0.0  <- el commit que sí era la release
```

La etiqueta `v2.0.0` se creó sobre `HEAD` (`ecfb03e`) en vez de sobre `d9b40db`. El árbol
estaba limpio y las 22 puertas en verde, así que nada avisó. Se descubrió al comparar con
`origin/main`, y hubo que borrar la etiqueta y volver a crearla sobre el commit correcto.

## 2. Por qué la causa no era el diseño de ramas

La explicación cómoda es «el sitio comparte rama con el núcleo». No es lo que falló:

- **El commit de release no contenía ni un fichero del sitio.** `git show --stat d9b40db`
  lista 11 ficheros: `.well-known/ai.txt`, `CHANGELOG.md`, `CITATION.cff`, `Cargo.lock`,
  `Cargo.toml`, `README.md`, `STATUS.md`, `docs/roadmap.md`, `examples/metrics.json`,
  `llms.txt` y `scripts/check_versions.py`. Cero de `site/`, cero de `tools/web/`.
- **El error fue no mirar.** La etiqueta se puso sobre `HEAD` sin comprobar que `HEAD` fuera el
  commit publicado. Con el sitio en otra rama, `HEAD` habría seguido siendo el mismo `HEAD`, y
  el error habría sido idéntico.
- **La etiqueta correcta convive con `site/` en `main`.** Hoy `main` contiene el sitio y la
  etiqueta apunta al commit correcto. Las dos cosas no se estorban.

Mover el sitio de rama no habría evitado el fallo. Comprobar antes de etiquetar sí, y eso es
lo que se implementó.

## 3. Qué se hizo: `scripts/tag-release.sh`

La etiqueta ya no se crea a mano. `scripts/tag-release.sh` (recetas `just release-tag` y
`just release-check`) se niega a etiquetar salvo que se cumplan cuatro condiciones, y dice cuál
falla:

| Condición | Qué impide |
| --- | --- |
| Árbol limpio, sin ficheros sin seguimiento | Publicar un commit distinto de lo verificado |
| `HEAD` **es** `origin/main`, leído del remoto en ese momento | La etiqueta fuera de `main` — el fallo de la `v2.0.0` |
| `check_versions.py` en verde | Etiquetar una versión que el CHANGELOG no documenta |
| La etiqueta no existe apuntando a otro commit | Reetiquetar en silencio un commit ya publicado |

La segunda es la que faltaba. No depende de cómo esté organizado el árbol: depende de comparar
`HEAD` con el remoto justo antes de etiquetar. Funciona igual con el sitio dentro de `main` que
fuera, con uno o con cinco procesos externos escribiendo a la vez.

Cuando la etiqueta existe y apunta a `HEAD`, el script no hace nada salvo confirmar que está
publicada: es idempotente, se puede lanzar dos veces.

## 4. El acoplamiento real entre el sitio y el núcleo

Medido sobre `main` en la `v2.0.0`: 384 ficheros versionados, de los cuales 16 están bajo
`site/` y 33 bajo `tools/web/` (un 12,8 % del total).

Seis scripts hablan del sitio:

| Script | Papel |
| --- | --- |
| `scripts/check_versions.py` | `site/index.html` es **1 de los 4 titulares canónicos** de versión |
| `scripts/check-css-classes.py` | Audita clases, hojas y bundles del sitio |
| `scripts/check_metrics.py` | Reglas de banda de métricas para `site/index.html` |
| `scripts/audit-residual.sh` | Busca restos de versiones viejas, incluido `site/index.html` |
| `scripts/check_site_ux.mjs` | Auditoría de experiencia (proceso externo) |
| `scripts/emit_og_image.mjs` | Genera la imagen social (proceso externo) |

De los 22 pasos de `scripts/verify.sh`, **tres fallan en duro** si `site/` no existe:

- `check-css-classes.py`: `falta el directorio site` (comprobación explícita de `SITE.is_dir()`).
- `check_versions.py`: `falta site/index.html`, porque está en `VERSION_HOLDERS`.
- `check_metrics.py`: `site/index.html` está en `rules_for()` y `check_files()` escribe
  `x falta site/index.html` y devuelve `False`.

> **Corrección (v2.1.0).** Este documento afirmaba en su primera versión que `check_metrics.py`
> se saltaba su regla *en silencio* porque filtraba con `if path.is_file()`. Es falso: ese
> `if path.is_file()` está en `derive()`, sobre el glob de `crates/core/*/Cargo.toml`, no en la
> comprobación de ficheros. `rules_for()` devuelve las claves
> `README.md`, `llms.txt`, `.well-known/ai.txt` y `site/index.html`, y `check_files()` falla en
> duro cuando falta cualquiera de ellas. El error importaba: hacía que el coste del split
> pareciera dos comprobaciones desactivadas y una degradada; son **tres** desactivadas, y la
> vigilancia sobre la versión y sobre las métricas publicadas se pierde entera.

## 5. Por qué no se hizo el split

`git subtree split --prefix=site` reescribe historia y sólo entiende **un** prefijo; el sitio
son dos (`site/` y `tools/web/`), así que harían falta dos splits y una fusión. El coste
medido, a cambio de nada que el guardián de etiquetas no dé ya:

- Habría que **desactivar tres comprobaciones duras**, que es exactamente lo contrario de lo
  que se quiere al aislar: se perdería vigilancia sobre la versión publicada, sobre las hojas
  de estilo y sobre las métricas del sitio, y no se ganaría ninguna.
- El proceso externo escribe `site/` **mientras** se trabaja en el núcleo. Un `git rm -r site`
  en `main` le rompe la herramienta (`npm --prefix tools/web`) en el acto, sin forma de
  coordinarse.
- El árbol es compartido. Una operación destructiva sobre 49 ficheros no se puede deshacer con
  un `git checkout`: los commits del otro proceso seguirían apuntando a un árbol que ya no
  existe.

El aislamiento que se buscaba —que el proceso del sitio no pueda romper una release del
núcleo— se consigue en el punto donde se rompía, que es la creación de la etiqueta.

## 6. Si algún día se hace el split

No es una decisión cerrada, pero tiene precondiciones. En este orden:

1. **Parar el proceso externo** y confirmar que el árbol está quieto (`git status` limpio
   durante varios minutos seguidos, no una vez).
2. **Hacer visibles las ausencias** antes de mover nada. Ya está resuelto: las tres
   comprobaciones fallan en duro con un mensaje que nombra el fichero que falta
   (`falta el directorio site`, `falta site/index.html`). No hay ninguna que se calle.
3. Aceptar por escrito que `check_versions.py` vigila **3 titulares** en vez de 4 en la rama
   del núcleo, y que `check-css-classes.py` no se ejecuta allí.
4. Crear la rama del sitio conservando la historia (`git subtree split --prefix=site` y, por
   separado, `--prefix=tools/web`, fusionados), verificar que `git log --follow` de
   `site/index.html` llega hasta el primer commit del sitio, y sólo entonces retirar los
   directorios de `main`.
5. Reetiquetar la release **después** del movimiento, con `just release-tag`, que ya exige
   `HEAD == origin/main`.

Mientras las precondiciones 1 y 2 no se cumplan, el split resta más de lo que suma.

## 7. El guardián que ya no se puede olvidar (`v2.1.0`)

`scripts/tag-release.sh` resuelve el problema, pero **hay que acordarse de usarlo**. Un
`git tag -a v2.1.0 && git push --tags` a mano seguía siendo posible, y es exactamente lo que
ocurrió en la `v2.0.0`: el script correcto existía en el árbol y no se ejecutó.

Desde la `v2.1.0` el hook `pre-push` que instala `scripts/install-hooks.sh` comprueba las
etiquetas **antes de subirlas**, delegando en `scripts/tag-guard.sh`. Para cada ref
`refs/tags/vX.Y.Z` que vaya en el push, el sha etiquetado tiene que ser uno de estos dos:

| Se acepta si… | Por qué |
| --- | --- |
| el sha es `origin/main` en ese momento | la etiqueta señala el árbol publicado |
| el sha es el `main` que va **en ese mismo push** | publicar commit y etiqueta juntos es legítimo |

Cualquier otra cosa aborta el push con el sha local, el de `origin/main` y el de `main` enviado.
Las etiquetas que no son de release (`v1.9.0-final` y similares) no se tocan: son hitos internos
de otro proceso y no publican nada.

La diferencia con `tag-release.sh` no es de rigor, es de quién se acuerda. El script hay que
invocarlo; el hook se ejecuta siempre. Verificado en la `v2.1.0`: con `HEAD` tres commits por
delante de `origin/main`, `just release-check` y el hook dicen lo mismo y por el mismo motivo.

Lo que **no** se hizo, y por qué: no se creó ninguna rama `site`, no se ejecutó
`git subtree split`, y `site/` y `tools/web/` siguen en `main`. El commit de release de la
`v2.0.0` (`d9b40db`) tocó **11 ficheros, ninguno de `site/` ni de `tools/web/`**: el sitio no
pudo mover la etiqueta. Moverlo de rama tampoco la habría salvado, porque el error fue etiquetar
`HEAD` sin mirar si era el commit publicado, y `HEAD` habría sido el mismo con el sitio fuera.
