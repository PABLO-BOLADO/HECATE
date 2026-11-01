# `docs/research/` · Formalización y propuesta arquitectónica

> **Estado:** **propuestas**, no decisiones aprobadas. Nada de lo que hay aquí está implementado.
> Este directorio se produjo en una sesión de **diseño y formalización** (2026-10-27) y no toca
> código de producción, no crea etiquetas y no modifica `Cargo.toml` ni `pyproject.toml`.

---

## Aviso sobre la procedencia de las citas

Este es el punto más importante del índice y conviene leerlo antes que cualquier documento.

Los documentos citan trabajos externos. Esas citas **no se han podido verificar
bibliográficamente**: la sesión no tuvo acceso a bases de datos ni a red. Por tanto cada
afirmación va marcada con uno de estos tres niveles:

| Marca | Significado | ¿Se puede publicar fuera del repo? |
| --- | --- | --- |
| `[REPO]` | Verificada leyendo el código del repositorio, con ruta y línea | Sí: es reproducible con `git grep` |
| `[BRIEFING]` | Viene del resumen de investigación del encargo. **Sin verificar** | **No**, mientras no se compruebe el paper y su venue |
| `[HIPÓTESIS]` | Inferencia propia que necesita un experimento | No: hay que declararla como tal |

**Riesgo explícito:** los nombres de trabajos que aparecen (Symphony-MoE, NinaXander, BTS/Nexus,
Cascadia, Skill-MoE / Symbolic-MoE, Narwhal, CacheGen, `HazyResearch/ncm`) proceden del briefing.
**Ninguno se ha comprobado contra una fuente primaria en esta sesión.** Antes de citarlos en un
README o en una release, hay que:

1. Localizar el paper y anotar **venue y año reales**.
2. Comprobar la **licencia** del código de referencia antes de copiar una sola línea
   (ver `01-ncm-vs-diffusion-vs-tokenization.md` §1.4).
3. Sustituir la marca `[BRIEFING]` por la referencia verificada.

Mientras eso no ocurra, la política del repositorio es: **lo que va `[BRIEFING]` no se publica como
propio.**

---

## Índice

| Documento | Qué responde | Entregable clave |
| --- | --- | --- |
| [`00-repo-inventory.md`](00-repo-inventory.md) | ¿Qué existe de verdad? | 66 `.rs` y 32 `.py` con responsabilidad real, 5 traits con veredicto de «servicio real vs mock», 11 ADRs tabulados, todos los benchmarks clasificados, mapa del modo dual y mapa de expertos |
| [`01-ncm-vs-diffusion-vs-tokenization.md`](01-ncm-vs-diffusion-vs-tokenization.md) | ¿Qué es NCM y qué hay implementado? | Tres arquitecturas comparadas + auditoría línea a línea: 7 piezas reales, 12 que son solo el nombre, y 6 piezas (C1–C6) que faltan |
| [`02-heterogeneous-expert-composition.md`](02-heterogeneous-expert-composition.md) | ¿Se pueden mezclar expertos de modelos distintos? | Tres regímenes con coste y riesgo + los 4 mecanismos que el repo ya tiene (y los 4 que no) |
| [`03-dual-mode-local-cluster.md`](03-dual-mode-local-cluster.md) | ¿Cómo se consolida el modo dual? | Máquina de estados con 3 estados y 4 transiciones medibles + tabla de **qué estado se pierde** en cada una |
| [`04-efficiency-upgrade.md`](04-efficiency-upgrade.md) | ¿Qué upgrade es sustancial y medible? | 4 vías ordenadas por ganancia/coste + 6 vías ya medidas y perdidas que no se deben repetir |
| [`05-gap-analysis.md`](05-gap-analysis.md) | Las cinco preguntas del usuario, respondidas | Tabla pregunta/respuesta/evidencia/qué falta, con un camino para cada «no» |
| [`06-architecture-proposal.md`](06-architecture-proposal.md) | ¿Qué se propone exactamente? | Firmas completas de `ModeController` y `ExpertRouter`, política de expertos y tabla de eficiencia priorizada |
| [`07-implementation-plan.md`](07-implementation-plan.md) | ¿En qué orden se hace? | 7 fases con criterio de salida medible y, por fase, el riesgo de falsa salida |
| [`08-ncm-transformer-objective.md`](08-ncm-transformer-objective.md) | ¿Qué se le pide aprender al transformer? | Objetivo elegido (causal LM) con su justificación medida: 18,4 s/época, ~97 épocas de presupuesto, y por qué MLM y el contraste con la cabeza se descartan |
| [`10-deep-research-2026-Q4.md`](10-deep-research-2026-Q4.md) | ¿Qué dice la literatura de 2026 y qué hacemos con ella? | Cinco ejes con tablas de decisión (incorporar / hibridar / descartar), **20 papers consultados en `arxiv.org`** (8 con abstract completo, 12 solo título, declarado en cada fila), y una explicación falsable del techo de especialización del 37,5 % |

> **`10` es el primer documento de este directorio con citas consultadas en red.** El aviso de arriba
> describe la situación de los documentos `00`–`08`, escritos sin red. `10` se escribió **con red**:
> cada referencia se consultó en `arxiv.org` en la misma sesión, y cada una declara **cuánto se
> leyó** (`[A]` abstract completo · `[T]` solo título). Por eso usa `arXiv:<id>` en lugar de
> `[BRIEFING]`, y por eso **sí se puede publicar fuera del repo**.

| documento | pregunta que responde | qué contiene |
| --- | --- | --- |
| [`14-deep-research-2027-Q1.md`](14-deep-research-2027-Q1.md) | ¿Qué papers de 2025–2026 pueden mover la barra, y cuáles no se pueden ni citar? | Los 12 papers verificados contra la API de arXiv con abstract completo `[A]`, las cifras del enunciado contrastadas una a una, los **7 que no tienen identificador comprobable** y quedan fuera, y dos hallazgos que cambian el plan: el Conformal Cascade ya está implementado desde la `v3.6.2`, y está validado en **opción múltiple**, no en generación abierta |
| [`15-priority-matrix-2027-Q1.md`](15-priority-matrix-2027-Q1.md) | ¿Cuáles se implementan y en qué orden? | `(Ganancia × Novedad) / (Coste × Riesgo)` sobre los 12, con el criterio de detención medido (9 papers con ganancia ≥3, así que no se dispara) y los 8 que se implementan con destino y test de activación |

> **El aviso sobre el `11` se cumple y el hueco se declara.** Esta serie salta del `10` al `14`: los
> `11`, `12` y `13` los ocuparon otros documentos (`12-technology-inventory.md` y
> `13-priority-matrix.md` existen; el `11` no existe y nunca existió). El `14` y el `15` siguen la
> numeración real del directorio, no la que pedía el enunciado del prompt 64.

---

## Los cinco hallazgos que resumen todo

1. **No hay punto único de decisión para el modo.** El «modo» es el primer argumento de la CLI
   (`hecate-node/src/main.rs:86-118`). No existe tipo de modo, ni fichero de configuración, ni
   variable de entorno. Un nodo en `serve` **no puede** unirse a un clúster sin reiniciarse.

2. **El transformer no es NCM.** Implementa un fragmento denso causal sin cabeza de salida ni
   embeddings (`ncm_transformer/layer_fragment.py:238-266`) y no está conectado al tokenizador. El
   tokenizador, en cambio, **sí** implementa cuantización residual real
   (`tokenizer_wrapper.py:316-349`). La pieza que falta es justo la que define a NCM: la jerarquía
   de niveles.

3. **La mitad del «estado» que se suele citar no existe.** `kv_cache.rs:43` es un cuantizador, no
   un almacén; `session_hash.rs:34` solo guarda la lista de nodos. **No hay KV cache de ejecución
   en el repositorio.** Cualquier diseño que prometa preservarlo estaría mintiendo.

4. **La frontera de motores no está cableada al servicio.** `InferenceBackend` tiene 5
   implementadores y **solo `LlamaCpp` ha hablado con un binario**, en 6 tests desactivados por
   defecto. `from_kind` solo se usa en `bench-engine`.

5. **Hay un bug de cableado de una línea que desactiva «Composition of Experts» entera.**
   `dataplane/server.py:200-210` construye `PlaneSettings` sin `hardware=` ni `expert_id`, así que
   cualquier nodo real anuncia `has_telomerase=False` y `local_models=[]`. Es la fase P del plan.

---

## Las tres decisiones que el usuario debe tomar

Ninguna de las tres se puede tomar por el lector de estos documentos: son de producto.

### Decisión 1 — ¿NCM se audita o se renombra?

- **(a) Implementar** C1–C6 (`01-*.md` §2.4): codebooks multigranular, nested dropout, cabeza de
  códigos, puente de dimensiones, bucle de generación. Es investigación aplicada; puede no
  converger.
- **(b) Renombrar** `ncm_tokenizer`/`ncm_transformer` a lo que son y corregir `docs/ncm.md`. Cuesta
  una tarde y elimina el riesgo reputacional de inmediato.

**Recomendación de los documentos:** hacer **(b) ya** y dejar **(a)** como línea de investigación
sin fecha. Nada impide hacer (a) después sobre un nombre honesto.

### Decisión 2 — ¿Misma familia de expertos o cross-family?

- **Misma familia + Symphony-MoE**: el código ya asume familia única (`catalog.py:130-236`,
  `merge.py:135-141`). Coste medio.
- **Cross-family + NinaXander**: un adaptador entrenado por cruce. Coste alto, y hoy no hay ni un
  segundo modelo cargado (`final.md:65`).

**Recomendación:** misma familia por defecto, con la condición de reapertura de tres puntos de
`02-*.md` §5.

### Decisión 3 — ¿El modo dual usa heartbeat simple o quórum?

- **Heartbeat simple**: cero código de consenso nuevo, ya existe el bucle (`lib.rs:607-620`). Un
  solo punto de fallo: si el orquestador muere, nadie re-elige.
- **Quórum**: tolera la caída del orquestador y evita split-brain, pero **no existe nada** de
  membresía ni votación, y hacerlo mal es peor que no hacerlo.

**Recomendación:** heartbeat simple en la fase A, con condición de reapertura medible (dos nodos
aislados del tercero produciendo una decisión contradictoria, reproducible).

---

## Cómo se relaciona esto con el resto de la documentación

| Documento existente | Relación |
| --- | --- |
| `docs/ncm.md` | **Contradicho** por `01-*.md` §2.3 en cuatro puntos: torre de reconstrucción, `vocab_size`, `train()` y `to_json()`/`*.vqvae` |
| `docs/architecture.md` | Complementado: su «plano de datos compartido vs por nodo» (`:203-204`) es el antecedente del modo dual, pero no hay máquina de estados |
| `docs/redundancy.md` | Complementado: declara «no hay consenso, el orquestador es la única autoridad» (`:149`), que es exactamente la decisión 3 |
| `docs/adr/0008` y `0009` | Ejemplos del formato de condición de reapertura que los ADRs nuevos deben seguir |
| `docs/benchmarks/` | Fuente de todas las cifras citadas en `00-*.md` §0.4. Ninguna cifra nueva se introduce aquí |
| `docs/roadmap.md` | El plan de `07-*.md` **no** sustituye al roadmap: lo complementa con fases de consolidación |

---

## Verificación

Esta sesión **no ha tocado código de producción**. En consecuencia:

- `just check` y `just audit` siguen en el mismo estado que antes de la sesión, porque solo se han
  añadido ficheros `.md` en un directorio nuevo.
- **No se ha creado ninguna etiqueta.** La sesión produce documentos, no releases.
- **No se ha commiteado nada.** El árbol está compartido con un proceso externo que trabaja en
  los ficheros del otro frente.
- **El índice para LLM no se ha modificado.** Queda pendiente de enlace desde la sección
  «Documentación canónica»; esa edición requiere aprobación explícita, porque un índice mal
  puesto se propaga a quien lo lea.

Para comprobar que solo se han añadido documentos:

```bash
git status --porcelain docs/research
```

Debe mostrar únicamente ficheros nuevos bajo `docs/research/`.
