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

El flag es de la **cuenta**, no del contenido. Por eso la solución no es esperar a una
apelación: es sacar el repositorio de la cuenta marcada y ponerlo bajo la organización
`PABLO-BOLADO` (id `198443207`, creada en 2025), que no está marcada. La organización ya publica
`PABLO-BOLADO/MESH_SILOS`, visible sin credenciales, lo que confirma que el namespace sano sirve.

Tras la migración:

| Antes | Después |
| --- | --- |
| `github.com/PABLO-BOLADO/HECATE` (404 público) | `github.com/PABLO-BOLADO/HECATE` (visible) |
| Cuenta personal marcada | Organización sin marcar |
| Remoto `origin` con el owner antiguo | `git@github.com:PABLO-BOLADO/HECATE.git` |

El nombre del repositorio no cambia, así que la URL final es `github.com/PABLO-BOLADO/HECATE` y
se conservan historial, etiquetas, releases y, si la transferencia se hace desde los ajustes
del repositorio, también los metadatos de GitHub (issues, PRs, estrellas, deploy keys). Las
URL antiguas quedan redirigidas de forma permanente mientras GitHub mantenga la redirección.

## Por qué no Codeberg

Una revisión anterior de este documento proponía Codeberg como fuente canónica. **No se usó
nunca**: no existe cuenta ni remoto allí, y el titular solo tiene cuenta de GitHub. La
propuesta se retiró de todos los metadatos (`CITATION.cff`, `.well-known/ai.txt`, `llms.txt`)
para no publicar enlaces que no resuelven. Si algún día se añade un espejo, se decidirá con
una cuenta real y se documentará aquí antes de tocar los enlaces.

## Estado actual (honesto)

| Paso | Estado |
| --- | --- |
| 1. Apelación del flag en GitHub Support (`Account Questions` → `Appeal a flagged account`) | **pendiente, lo abre el titular de la cuenta** |
| 2. Todo el trabajo publicado en el remoto antiguo antes de mover nada | **hecho** (`git push origin main --tags`) |
| 3. Transferencia `PABLO-BOLADO/HECATE` → `PABLO-BOLADO/HECATE` | **pendiente: se hace desde los ajustes del repositorio, con el titular autenticado** |
| 4. Remoto `origin` apuntando a la organización | **pendiente, depende del paso 3** |
| 5. Enlaces públicos a `github.com/PABLO-BOLADO/HECATE` | **hecho** en `site/`, `pyproject.toml`, `Cargo.toml`, `CITATION.cff`, `.well-known/ai.txt` y `llms.txt` |
| 6. Comprobación sin credenciales de que la URL nueva resuelve | **pendiente, depende del paso 3** |

Ningún script de este repositorio finge que la migración está hecha. `just links` reporta
como no resolubles las URL que aún no existen, que es la verdad mientras dure la ventana de
transferencia.

Detalle importante de orden: el paso 2 **antes** del 3. Si se transfiere con commits locales
sin publicar, se pierden si algo sale mal; publicados, la transferencia no puede llevarse por
delante nada que no esté ya replicado.

## Cómo completar la migración

El titular de la cuenta, desde el navegador con sesión iniciada:

1. Abrir `github.com/PABLO-BOLADO/HECATE` → **Settings** → **Danger Zone** →
   **Transfer ownership**.
2. Nuevo propietario: `PABLO-BOLADO`. Confirmar escribiendo el nombre del repositorio, `HECATE`.
3. Comprobar que la redirección funciona: la URL antigua debe llevar a la nueva.

Requisitos: ser administrador del repositorio y tener permiso para crear repositorios en la
organización.

Si GitHub rechaza la transferencia desde una cuenta marcada, el camino alternativo conserva
el 100 % del historial, pero se pierden los metadatos del panel (issues, PRs, estrellas):

```bash
# Con la organización ya creada y un repositorio vacío llamado HECATE
git remote set-url origin git@github.com:PABLO-BOLADO/HECATE.git
git push -u origin main --tags
```

En ambos casos, después:

```bash
git remote -v                     # debe decir git@github.com:PABLO-BOLADO/HECATE.git
git ls-remote --tags origin       # deben aparecer todas las etiquetas
```

## Mientras dure la ventana de transferencia

GitHub mantiene la redirección del owner antiguo, así que el remoto viejo sigue funcionando
y un `git push` a `PABLO-BOLADO/HECATE` aterriza en el destino nuevo. Aun así, durante la
ventana no conviene publicar etiquetas nuevas: una etiqueta creada contra un owner a mitad de
transferencia puede quedar apuntando a un namespace que ya no existe para terceros.

```bash
just audit                                  # la verificación de siempre
git tag -a v0.6.1 -m "v0.6.1 — ..."
git push origin main --tags                 # con origin ya en la organización
```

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
