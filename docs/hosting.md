# Alojamiento: la organización `PABLO-BOLADO` como fuente canónica

## Qué ocurrió

La cuenta de GitHub `PABLO-BOLADO` quedó marcada (*flagged*) por el sistema antispam de
GitHub. El síntoma es un **fallo silencioso**: la cuenta y todos sus repositorios pasan a
devolver `404` a usuarios no autenticados, sin correo, sin aviso y sin entrada en el panel.

Lo insidioso es que **el dueño es la única persona que no ve el 404**. Con sesión iniciada
todo funciona con normalidad, así que el repositorio parece público mientras está invisible
para el mundo. Un enlace compartido en una respuesta, un paper o un LLM que lo citó deja de
resolver, y no hay forma de enterarse salvo comprobándolo a propósito.

## La decisión: mover el repositorio a la organización

La hipótesis de partida era que el flag afecta a la **cuenta** y no al contenido, así que
bastaba con sacar el repositorio de la cuenta marcada y ponerlo bajo la organización
`PABLO-BOLADO` (id `198443207`, creada en 2025). Se verificó con `PABLO-BOLADO/MESH_SILOS`, que
respondía `200` sin credenciales en ese momento.

Movimiento ejecutado (resultado real, no el previsto):

| Antes | Después |
| --- | --- |
| `github.com/PABLO-BOLADO/HECATE` (404 público) | `github.com/PABLO-BOLADO/HECATE` (404 público) |
| Cuenta personal marcada | Organización también oculta a invitados |
| Remoto `origin` con el owner antiguo | `git@github.com:PABLO-BOLADO/HECATE.git` |

El nombre del repositorio no cambia, así que la URL final es `github.com/PABLO-BOLADO/HECATE`. Al
no aceptar GitHub la transferencia, el contenido se replicó con `git push`: se conservan
historial, etiquetas y releases, pero **no** los metadatos del panel (issues, PRs, estrellas)
del repositorio original.

**Importante: para trabajar, el flag es irrelevante.** El titular, con sesión iniciada, crea
repositorios, hace `push`, etiqueta, abre issues y ve todo con normalidad. La marca solo
afecta a la visibilidad **anónima**, es decir, a cualquiera que abra la URL sin sesión. Por
eso el repositorio es completamente funcional como entorno de desarrollo; lo que queda
pendiente es que un desconocido pueda verlo.


## Por qué no Codeberg

Una revisión anterior de este documento proponía Codeberg como fuente canónica. **No se usó
nunca**: no existe cuenta ni remoto allí, y el titular solo tiene cuenta de GitHub. La
propuesta se retiró de todos los metadatos (`CITATION.cff`, `.well-known/ai.txt`, `llms.txt`)
para no publicar enlaces que no resuelven. Si algún día se añade un espejo, se decidirá con
una cuenta real y se documentará aquí antes de tocar los enlaces.

## Estado actual (honesto)

| Paso | Estado |
| --- | --- |
| 1. Todo el trabajo publicado en el remoto antiguo antes de mover nada | **hecho** (`git push origin main --tags`) |
| 2. Transferencia `PABLO-BOLADO/HECATE` → `PABLO-BOLADO/HECATE` desde los ajustes | **rechazada por GitHub**: `422 · Repository transfers not available for this account`. Una cuenta marcada no puede transferir. |
| 3. Alternativa ejecutada: repositorio vacío creado en la organización | **hecho** (`PABLO-BOLADO/HECATE`, público) |
| 4. Historial y etiquetas empujados a la organización | **hecho**: `24` commits y `v0.3.0`–`v0.6.0` verificados con `git ls-remote` |
| 5. Remoto `origin` apuntando a la organización | **hecho** (`git@github.com:PABLO-BOLADO/HECATE.git`) |
| 6. Enlaces públicos a `github.com/PABLO-BOLADO/HECATE` | **hecho** en `site/`, `pyproject.toml`, `Cargo.toml`, `CITATION.cff`, `.well-known/ai.txt` y `llms.txt` |
| 7. Comprobación **sin credenciales** de que la URL nueva resuelve | **devuelve `404`**, que es el comportamiento esperado mientras la cuenta esté marcada |
| 8. Apelación del flag en GitHub Support | **pendiente, lo abre el titular de la cuenta** |

### Por qué el `404` anónimo no bloquea el trabajo

Mover el repositorio a la organización **no** ha cambiado la visibilidad anónima. Comprobado
sin credenciales, después del traslado:

| Consulta anónima | Resultado |
| --- | --- |
| `api.github.com/orgs/pbswork/repos` | `200` y lista `PABLO-BOLADO/HECATE` y `PABLO-BOLADO/MESH_SILOS` como `public` |
| `api.github.com/repos/PABLO-BOLADO/HECATE` | `404` |
| `github.com/PABLO-BOLADO/HECATE` | `404` |
| `github.com/PABLO-BOLADO` (página de la organización) | `404` |
| `github.com/PABLO-BOLADO/MESH_SILOS` | `404` — respondía `200` minutos antes del traslado |
| `github.com/rust-lang/rust` (control) | `200` |
| Proxy externo sobre `github.com/PABLO-BOLADO/HECATE` | `404`, confirmado desde otra red |

La API de la organización sigue describiendo los repositorios como públicos mientras la web
los oculta a los visitantes sin sesión. La consecuencia práctica es que el flag viaja con la
identidad: cualquier namespace del titular, incluida la organización, queda oculto a
guests. Crear el repositorio nuevo no lo empeoró de forma demostrable, pero tampoco lo
arregló, y la hipótesis de que el flag era solo de la cuenta personal no se sostuvo.

**Con sesión iniciada todo funciona**: crear repositorios, `push`, etiquetas, issues y la
web del proyecto. El flag no limita el desarrollo, solo la audiencia. Ese es el motivo por el
que este detalle se documenta y no se trata como un bloqueante.

Lo que **sí** está resuelto, y no es poco: el contenido ya no vive en un único sitio. El
historial completo, las cuatro etiquetas y el árbol de trabajo están replicados en un
namespace distinto del marcado. La apelación deja de ser urgente para no perder trabajo.

Ningún script de este repositorio finge que la migración está hecha. `just links` reporta
como no resolubles las URL que no responden, que es la verdad.

Detalle importante de orden: publicar **antes** de mover. Si se traslada con commits locales
sin publicar, se pierden si algo sale mal; publicados, el traslado no puede llevarse por
delante nada que no esté ya replicado.

## Cómo se hizo el traslado

1. `git push origin main --tags` contra el remoto antiguo, para que nada quedara solo en local.
2. **Settings → Danger Zone → Transfer ownership** con destino `PABLO-BOLADO`. GitHub lo rechazó
   con `422`: una cuenta marcada no puede transferir.
3. Alternativa: crear `PABLO-BOLADO/HECATE` vacío (público, sin README ni licencia) desde la
   organización.
4. `git remote set-url origin git@github.com:PABLO-BOLADO/HECATE.git`
5. `git push -u origin main` y `git push origin --tags`.

Consecuencia de la alternativa: se conserva el 100 % del historial, pero no los metadatos del
panel (issues, PRs, estrellas) del repositorio original. Y, como queda documentado arriba, la
visibilidad anónima sigue dependiendo de la apelación.

## Si la apelación no prospera

Un alojamiento cuyo modo de fallo es invisible no puede ser la única fuente pública. Las
opciones, en orden de coste:

1. **Apelar** (`Account Questions` → `Appeal a flagged account`). Es lo primero y lo único que
   devuelve la visibilidad anónima a la normalidad.
2. **Espejo en otra forja** con una cuenta distinta de la marcada. Requiere crear esa cuenta;
   hasta entonces no se anunciará ningún enlace, porque un espejo que no existe es peor que
   ninguno.
3. **Publicación de artefactos por otra vía**: el sitio en `hecateforge.com` (Cloudflare, no
   depende de GitHub) y los binarios como artefactos de *release* alojados fuera del
   repositorio.

## Publicar a partir de ahora

El remoto ya es la organización, así que cada release se publica una sola vez:

```bash
just audit                                  # la verificación de siempre
git tag -a v0.6.1 -m "v0.6.1 — ..."
git push origin main --tags
```

Comprobar con `git remote -v` que `origin` sigue en `PABLO-BOLADO` antes de etiquetar. Si alguien
restaura el remoto antiguo por error, las etiquetas acabarían en el namespace marcado.

## Auto-auditoría mensual

El fallo es silencioso, así que hay que comprobarlo a propósito. **Desde una sesión no
autenticada** —ventana privada, o `curl` sin credenciales— los enlaces deben resolver:

```bash
just links
# o a mano:
curl -s -o /dev/null -w '%{http_code}\n' https://github.com/PABLO-BOLADO/HECATE
curl -s -o /dev/null -w '%{http_code}\n' https://hecateforge.com
```

`scripts/check_hosting_links.py` automatiza esto: recorre los enlaces públicos declarados en
`llms.txt`, `ai.txt`, `CITATION.cff` y `README.md`, los pide **sin credenciales** y falla si
alguno no responde `2xx`/`3xx`. Detecta los tres casos que duelen:

- una cuenta o un repositorio marcado (404 en el canónico),
- un enlace a un destino que todavía no existe (404 en una migración a medias),
- un enlace interno que apunta a un fichero que ya no existe.

No está en `just check` ni en `scripts/verify.sh` porque **necesita red**: la regla del
proyecto es que la verificación obligatoria funcione sin conexión. Es una tarea manual
mensual, y la primera del mes.

## Lección para el diseño

Un alojamiento con fallo silencioso obliga a tener un plan que no dependa de él:

1. La fuente canónica no puede ser un servicio cuyo modo de fallo sea invisible.
2. Un namespace marcado se abandona, no se espera: el contenido sano se muda a uno que no lo
   esté.
3. Todo enlace público debe ser comprobable **sin** la sesión del dueño; si no, no hay
   auditoría posible.
4. El proyecto debe seguir siendo verificable y clonable sin su forja: de ahí que la
   verificación sea local y que los metadatos (`CITATION.cff`, `llms.txt`) viajen en el
   propio repositorio y no en un panel externo.
