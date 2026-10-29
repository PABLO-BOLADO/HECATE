# Estrategia de ramas

Este documento existe porque la `v2.0.0` se publicó mal y hubo que corregirla. Explica qué
pasó, por qué la causa no era la que parecía, y qué se hizo para que no vuelva a pasar.

## 1. Qué pasó

Entre el commit de release y la creación de la etiqueta se colaron tres commits de otro proceso
que escribía sobre el mismo árbol de trabajo:

```
ecfb03e  ajeno(...)       <- HEAD cuando se puso la etiqueta
09cd11b  ajeno(...)
82b5cb4  ajeno(...)
d9b40db  release: v2.0.0  <- el commit que sí era la release
```

La etiqueta `v2.0.0` se creó sobre `HEAD` (`ecfb03e`) en vez de sobre `d9b40db`. El árbol
estaba limpio y las 22 puertas en verde, así que nada avisó. Se descubrió al comparar con
`origin/main`, y hubo que borrar la etiqueta y volver a crearla sobre el commit correcto.

## 2. Por qué la causa no era el diseño de ramas

La explicación cómoda es «el sitio comparte rama con el núcleo». No es lo que falló:

- **El commit de release solo tocó manifiestos, documentación y scripts.** `git show --stat
  d9b40db` lista 11 ficheros, entre ellos `CHANGELOG.md`, `CITATION.cff`, `Cargo.lock`,
  `Cargo.toml`, `README.md`, `STATUS.md`, `docs/roadmap.md`, `examples/metrics.json` y
  `scripts/check_versions.py`. Ninguno de los que el otro proceso estaba escribiendo.
- **El error fue no mirar.** La etiqueta se puso sobre `HEAD` sin comprobar que `HEAD` fuera el
  commit publicado. Con el sitio en otra rama, `HEAD` habría seguido siendo el mismo `HEAD`, y
  el error habría sido idéntico.
- **La etiqueta correcta convive con lo que escribe el otro proceso.** Que `main` contenga
  ficheros ajenos no estorba: la etiqueta apunta a un commit concreto, no a la punta del árbol.

Mover esos ficheros a otra rama no habría evitado el fallo. Comprobar antes de etiquetar sí, y eso es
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
`HEAD` con el remoto justo antes de etiquetar. Funciona igual con ficheros ajenos dentro de `main` que
fuera, con uno o con cinco procesos externos escribiendo a la vez.

Cuando la etiqueta existe y apunta a `HEAD`, el script no hace nada salvo confirmar que está
publicada: es idempotente, se puede lanzar dos veces.

## 4. El guardián que ya no se puede olvidar (`v2.1.0`)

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

Lo que **no** se hizo, y por qué: no se creó ninguna rama y no se ejecutó `git subtree split`.
El commit de release de la `v2.0.0` (`d9b40db`) tocó **11 ficheros y ninguno era del trabajo
que hacía el otro proceso**: por eso ese trabajo no pudo mover la etiqueta. Moverlo de rama
tampoco la habría salvado, porque el error fue etiquetar `HEAD` sin mirar si era el commit
publicado, y `HEAD` habría sido el mismo con esos ficheros fuera.
