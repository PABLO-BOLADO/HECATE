# Contribuir a HECATE

Este repositorio se mantiene sin CI en la nube: **la verificación es local y obligatoria**.
Si `just check` no pasa en tu máquina, el cambio no entra.

- [Cómo preparar el entorno](#cómo-preparar-el-entorno)
- [Política de ramas](#política-de-ramas)
- [Conventional Commits](#conventional-commits)
- [Flujo de pull request](#flujo-de-pull-request)
- [Checklist antes de pedir revisión](#checklist-antes-de-pedir-revisión)
- [Qué se puede romper y qué no](#qué-se-puede-romper-y-qué-no)

## Cómo preparar el entorno

Requisitos: Rust (toolchain del `rust-toolchain` o superior), Python ≥ 3.10, `just` y Git.
En Windows, Git for Windows aporta además el `bash` que necesitan los scripts `.sh`.

```bash
rustup default stable                       # o el toolchain que pida el repo
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"    # Windows
.venv/bin/python   -m pip install -e ".[dev]"      # unix
rustup target add x86_64-pc-windows-gnu            # sólo Windows (linker de GNU)
git config core.hooksPath .githooks                # o: bash scripts/install-hooks.sh
just doctor                                        # ¿está todo?
```

`just doctor` informa de qué hay y qué falta. Es lo primero que se ejecuta cuando algo
falla de forma inexplicable.

## Política de ramas

`main` está **protegida**: sólo se integra mediante pull request, aunque el repositorio sea
público y el mantenedor sea una sola persona. La razón no es burocracia: `main` es lo que
consume `just audit`, y un commit directo se salta la revisión que el hook `pre-push` no
puede hacer (el hook comprueba que pasa, no que esté bien).

Nombres de rama:

| Prefijo | Para qué | Ejemplo |
| --- | --- | --- |
| `feat/<scope>/<descripcion>` | funcionalidad nueva | `feat/router/prioridad-por-latencia` |
| `fix/<scope>/<descripcion>` | corrección de un defecto | `fix/worker-net/fuga-de-sockets` |
| `docs/<descripcion>` | sólo documentación | `docs/scm-modularizacion` |
| `perf/<scope>/<descripcion>` | rendimiento sin cambio de comportamiento | `perf/profiler/bench-memoria` |
| `refactor/<scope>/<descripcion>` | reestructuración sin cambio funcional | `refactor/workspace-core` |
| `test/<scope>/<descripcion>` | sólo tests | `test/zoo/variante-inexistente` |
| `chore/<descripcion>` | herramientas, dependencias, andamiaje | `chore/justfile` |

`<scope>` es el crate o el área, en minúsculas y con guiones: `worker-net`, `scheduler`,
`router`, `profiler`, `orchestrator`, `dataplane`, `site`, `docs`.

**Una rama, un asunto.** Una rama que arregla un defecto y además reordena estilos produce
un diff que nadie puede revisar y un `git bisect` que no sirve.

## Conventional Commits

El asunto sigue el formato:

```
<tipo>(<scope>): <resumen en imperativo, minúsculas, sin punto final>
```

Tipos permitidos: `feat`, `fix`, `docs`, `perf`, `refactor`, `test`, `chore`.

Reglas que se revisan de verdad:

1. **El cuerpo explica el porqué, no el qué.** El qué ya está en el diff. Un commit que
   dice «añade RwLock» no dice nada; uno que dice *«con Mutex cada petición pagaba una
   exclusión mutua para leer un cliente ya creado»* sí.
2. **Los cambios de comportamiento van con su medición**, si la hay. Si no la hay, se dice.
3. **Un commit, un motivo.** Si el asunto necesita un «y», probablemente son dos commits.
4. **Nunca `git add -A` ni `git add .`.** Rutas explícitas siempre. Con `-A` se arrastra
   trabajo en curso ajeno al commit; ya ocurrió una vez y quedó documentado en
   `docs/incidents/git-authorship.md`.

Ejemplo real del repositorio:

```
perf(profiler): rompe la cadena de dependencias del benchmark de memoria

El benchmark leía un búfer que también escribía, así que el tiempo medido
incluía la escritura y la lectura se serializaba con ella. Se separan los dos
búferes para que el número sea ancho de banda de lectura y no una mezcla.
```

## Flujo de pull request

1. **Abre una rama** desde `main` actualizado, con el prefijo de la tabla.
2. **Trabaja en commits pequeños**, cada uno verde: `just check` debe pasar en cada commit
   que se publique, no sólo en el último.
3. **Ejecuta la verificación completa** localmente:

   ```bash
   just check     # lint + test (obligatorio)
   just audit     # versión, andamiaje, llms.txt y scripts/verify.sh
   ```

4. **Abre el PR** con esta descripción mínima:

   ```markdown
   ## Contexto
   Qué problema existe y por qué ahora.

   ## Cambio
   Qué hace el diff, en dos o tres frases.

   ## Verificación ejecutada localmente
   - [ ] `just check` en verde
   - [ ] `just audit` en verde
   - [ ] `cargo test --workspace`: N tests, 0 fallos
   - [ ] `pytest`: N tests, 0 fallos

   ## Riesgos y reversión
   Qué puede romperse y cómo se deshace.
   ```

5. **Revisión**: aunque el PR lo abra el mantenedor, se revisa antes de fusionar. El
   objetivo es que el diff se lea de aquí a un año.

## Checklist antes de pedir revisión

- [ ] `just check` en verde (fmt, clippy con `-D warnings`, ruff, mypy, tests).
- [ ] `just audit` en verde (versión alineada, andamiaje, `llms.txt`, `verify.sh`).
- [ ] Si cambia la API pública de un crate de `crates/core/`, hay ADR en `docs/adr/`.
- [ ] Si cambia un umbral o una garantía declarada, la documentación dice el número nuevo
      **y** el método con que se obtuvo.
- [ ] Si añade un `tokio::spawn`, tiene camino de cancelación (`JoinHandle` guardado o
      `CancellationToken`) y un test que lo demuestre.
- [ ] Si añade un cerrojo, está justificado en `docs/performance/hot-paths.md`.
- [ ] No hay `unwrap()` en código de producción (los tests los permiten, con `allow`).
- [ ] El CHANGELOG tiene una entrada bajo `## [Unreleased]`.

## Qué se puede romper y qué no

| Grupo | Crates | Política |
| --- | --- | --- |
| **Core** | `mesh-profiler`, `mesh-scheduler`, `mesh-router`, `mesh-worker-net`, `mesh-orchestrator` (y `mesh-proto`, `mesh-discovery`, `hecate-node`) | API congelada para v1.0. Un cambio incompatible necesita ADR y revisión. |
| **Experimental** | lo que viva en `crates/experimental/` | La API puede cambiar entre commits menores. La calidad no: pasa los mismos checks. |

Detalle y criterios de promoción en [`docs/scm.md`](docs/scm.md).

### Reglas duras del proyecto

1. **Cero CI en la nube.** Nada de GitHub Actions ni servicios equivalentes. La garantía es
   `scripts/verify.sh` más el hook `pre-push`.
2. **Cero stubs.** Un `todo!()`, un `unimplemented!()` o una función que devuelve un valor
   fijo «de momento» no entran. Si no está, se documenta que no está.
3. **Arquitectura híbrida.** Lo que decide *quién* ejecuta *qué* vive en Rust; lo que sabe
   *cuánto mide un tensor* vive en Python. Un cambio que mueva esa frontera necesita ADR.
4. **No se borra un test para que pase la verificación.** Si un test estorba, es porque
   descubrió algo: se corrige el código o se justifica el cambio de contrato en el PR.
