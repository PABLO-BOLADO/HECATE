# Alojamiento: Codeberg como fuente canónica y GitHub como espejo

## Qué ocurrió

La cuenta de GitHub `PABLO-BOLADO` quedó marcada (*flagged*) por el sistema antispam de
GitHub. El síntoma es un **fallo silencioso**: la cuenta y todos sus repositorios pasan a
devolver `404` a usuarios no autenticados, sin correo, sin aviso y sin entrada en el panel.

Lo insidioso es que **el dueño es la única persona que no ve el 404**. Con sesión iniciada
todo funciona con normalidad, así que el repositorio parece público mientras está invisible
para el mundo. Un enlace compartido en una respuesta, un paper o un LLM que lo citó deja de
resolver, y no hay forma de enterarse salvo comprobándolo a propósito.

## Por qué Codeberg

| Criterio | Codeberg | GitHub |
| --- | --- | --- |
| Gobernanza | fundación sin ánimo de lucro (Forgejo) | empresa |
| Uso del código para entrenar IA | no | según términos, configurables por repo |
| Flag silencioso de cuenta | no documentado | **sí**, es lo que ocurrió |
| Historial y APIs | completos | completos |
| Ecosistema de contribución | menor | mucho mayor |

No es una decisión contra GitHub en abstracto: es que un alojamiento cuyo modo de fallo es
«desaparecer sin avisar» no puede ser la **fuente canónica** de un proyecto que se cita. Sí
puede ser un espejo: si vuelve a caer, la referencia sigue en pie.

## Estado actual (honesto)

| Paso | Estado |
| --- | --- |
| 1. Apelación del flag en GitHub Support (`Account Questions` → `Appeal a flagged account`) | **pendiente, lo abre el titular de la cuenta** |
| 2. Remoto `codeberg` configurado | **pendiente: no lo he podido hacer sin credenciales** |
| 3. `git push codeberg main --tags` | **pendiente, mismo motivo** |
| 4. Enlaces públicos actualizados a Codeberg | **hecho** en `llms.txt`, `.well-known/ai.txt`, `CITATION.cff` y este documento |
| 5. GitHub como espejo | **pendiente** de que se levante el flag |

Ningún script de este repositorio finge que la migración está hecha. Los enlaces apuntan ya
a Codeberg porque **el destino no depende de que el push ocurra**: cuando ocurra, los enlaces
serán correctos, y mientras tanto `just links` los reportará como no resolubles, que es la
verdad.

## Cómo completar la migración

Necesita credenciales de Codeberg, así que lo ejecuta el titular:

```bash
# 1. remoto
git remote add codeberg git@codeberg.org:PABLO-BOLADO/HECATE.git
git remote -v                      # comprobar que origin y codeberg coexisten

# 2. todo el historial y las etiquetas
git push codeberg main --tags

# 3. verificar que el historial llegó completo
git ls-remote --tags codeberg | wc -l
git rev-list --count codeberg/main

# 4. el espejo se queda como estaba
git push origin main --tags
```

Si además se quieren migrar issues y PRs, existe `github-to-codeberg-migrator`, pero ese
estado no vive en el repositorio y no se puede verificar desde aquí.

## Sincronización con el espejo

Mientras GitHub sea sólo espejo, cada release se publica dos veces:

```bash
just audit                                  # la garantía de siempre
git tag -a v0.6.0 -m "v0.6.0 — ..."
git push codeberg main --tags                # fuente canónica
git push origin   main --tags                # espejo, si está visible
```

Regla: **Codeberg primero**. Si el espejo falla (o sigue marcado), la release existe igual.

## Auto-auditoría mensual

El fallo es silencioso, así que hay que comprobarlo a propósito. **Desde una sesión no
autenticada** —ventana privada, o `curl` sin credenciales— los enlaces deben resolver:

```bash
just links
# o a mano:
curl -s -o /dev/null -w '%{http_code}\n' https://codeberg.org/PABLO-BOLADO/HECATE
curl -s -o /dev/null -w '%{http_code}\n' https://github.com/PABLO-BOLADO/HECATE
```

`scripts/check_hosting_links.py` automatiza esto: recorre los enlaces públicos declarados en
`llms.txt`, `ai.txt` y `README.md`, los pide **sin credenciales** y falla si alguno no
responde `2xx`/`3xx`. Detecta los tres casos que duelen:

- el flag de GitHub (404 en el espejo),
- un enlace a Codeberg antes de que la migración esté hecha (404 en el canónico),
- un enlace interno que apunta a un fichero que ya no existe.

No está en `just check` ni en `scripts/verify.sh` porque **necesita red**: la regla del
proyecto es que la verificación obligatoria funcione sin conexión. Es una tarea manual
mensual, y la primera del mes.

## Lección para el diseño

Un alojamiento con fallo silencioso obliga a tener un plan que no dependa de él:

1. La fuente canónica no puede ser un servicio cuyo modo de fallo sea invisible.
2. Todo enlace público debe ser comprobable **sin** la sesión del dueño; si no, no hay
   auditoría posible.
3. El proyecto debe seguir siendo verificable y clonable sin su forja: de ahí que la
   verificación sea local y que los metadatos (`CITATION.cff`, `llms.txt`) viajen en el
   propio repositorio y no en un panel externo.
