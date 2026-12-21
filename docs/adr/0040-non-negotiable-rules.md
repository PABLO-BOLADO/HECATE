# ADR 0040 · Las once reglas no negociables

> Lectura obligatoria antes de abrir un ticket. Si este documento contradice al prompt maestro, gana
> este y hay que corregir el prompt: el maestro vive fuera del repositorio y un agente nuevo no lo ve,
> que es exactamente el problema que este ADR cierra.

- **Estado:** aceptado
- **Fecha:** 2026-11-02
- **Sustituye a:** nada. Recoge en el repositorio reglas que hasta hoy solo existían en el prompt.
- **Puerta asociada:** `scripts/check-rules.py`, paso 23 de `verify.sh`.

---

## El problema

Las once reglas llevan escritas desde la `v3.6.0` en el prompt maestro, que no está en el
repositorio. Cada una nació de un fallo concreto, y cada una se ha erosionado al menos una vez.
La `v3.9.0-rc1` es el ejemplo más caro: se etiquetó una release **sin volver a pasar la
verificación**, y `test_version_suffix` siguió afirmando la política anterior en `main`. Cuatro
tests rojos entraron con la etiqueta.

Una regla que solo está escrita en un documento externo no se cumple. Una regla que se comprueba
con un comando, sí.

## Numeración

El anterior ADR es el `0037`. **`0038` y `0039` no existen**: son números que los prompts 62 y 63
reservaron y nunca usaron, igual que el `0030`. Este documento usa el `0040` porque así lo pide el
ticket, y deja los huecos declarados aquí para que nadie los busque.

---

## Las once reglas

### Regla 1 · Cero stubs

- **Por qué existe.** En la `v3.6.0` se publicó un `check_metrics.py` que daba verde sin comprobar
  nada: dos fuentes que se copiaban la una a la otra. La release llevaba cifras que no verificaban
  nada y nadie lo vio porque la puerta decía verde.
- **Qué significa.** Todo el código compila, pasa tests, y tiene benchmark medido o `no medido`
  documentado. Una función con `todo!()` no entra en `main`. Un «verde» que no compara con nada es
  un stub disfrazado.
- **Cómo se verifica.**

  ```console
  git grep -n "todo!()\|unimplemented!()" -- "crates" "python"
  ```

  Debe devolver cero. Hoy devuelve cero.

### Regla 2 · Cero CI en la nube

- **Por qué existe.** El proyecto depende de hardware heterogéneo y no quiere que un runner ajeno
  decida qué es válido. Un runner de 2 núcleos no puede medir un factor de latencia.
- **Qué significa.** `bash scripts/verify.sh` es la única puerta, con sus 22 pasos y su recuento
  honesto de lo que no ejecuta.
- **Cómo se verifica.**

  ```console
  git grep -n "actions/checkout\|gitlab-ci"
  ```

  Debe devolver cero. Hoy devuelve cero.

### Regla 3 · A/B intercalado

- **Por qué existe.** La `v3.6.0` midió A/B en sesiones distintas y la deriva térmica cambió el
  0,5918 a 0,4578 sin que nadie lo notara. No era una regresión del código: era el portátil
  caliente.
- **Qué significa.** Toda comparación alterna las dos variantes **en la misma sesión**. Nunca una
  sesión por variante. Y el resultado no depende del orden: medir directo y luego inverso da lo
  mismo.
- **Cómo se verifica.** El arnés intercala por construcción (`metrica_21`, `metrica_26`), y
  `scripts/check-rules.py` comprueba que los benchmarks de comparación usan los dos órdenes.

### Regla 4 · Commit atómico y push inmediato

- **Por qué existe.** La `v3.6.2` estuvo tres días con commits sin subir. Una rama compartida se
  puede resetear; los commits locales se pierden.
- **Qué significa.** Cada ticket cierra con commit **y** push. No se acumulan commits.
- **Cómo se verifica.**

  ```console
  git log --oneline origin/main..HEAD
  ```

  Debe estar vacío. `scripts/tag-release.sh` lo exige antes de etiquetar; la regla 2 del
  `verify.sh` lo comprueba como paso 16.

### Regla 5 · Árbol limpio antes de codificar

- **Por qué existe.** La `v3.7.0` empezó con dos ficheros en estado `AD` de otra sesión, y se
  perdió media hora reconstruyendo el índice de ADR.
- **Qué significa.** `git status --porcelain` vacío antes de tocar nada. Si hay trabajo de otra
  sesión, se guarda y se recupera primero.
- **Cómo se verifica.**

  ```console
  git status --porcelain
  ```

  Debe estar vacío. Es el paso 16 de `verify.sh`.

### Regla 6 · La NCM no se toca como compresor

- **Por qué existe.** El [ADR 0025](0025-ncm-final-decision.md) cerró la NCM como **generador**
  (5,67 % de recuperación) y el [ADR 0027](0027-category-error-and-restoration.md) como
  **compresor *standalone*** (1,488 frente a 2,324 de `zstd`). Reabrir ese debate cuesta tres
  releases, y ya se reabrió dos veces.
- **Qué significa.** Los usos nuevos de la NCM —entropía, residual, federada, tokenizador, gauge,
  ComprExIT— son usos como **modelo de entropía** o **predictor**, no como compresor *standalone*.
  Si un ticket parece reabrir el debate, hay que detenerse y reportar.
- **Cómo se verifica.**

  ```console
  git grep -n "comprimir_bytes\|compresor_standalone" -- "crates" "python"
  ```

  Debe devolver cero. Hoy devuelve cero. Y el marcador `regla_6_ncm_no_se_toca` está en el
  docstring de `python/hecate/ncm/__init__.py`: `#[doc(alias)]` es un atributo de Rust y allí no
  existe, así que en Python la marca va en el docstring. Es una desviación declarada, no un olvido.

### Regla 7 · El organismo es el producto, no el orquestador

- **Por qué existe.** El agente de los prompts 46 a 50 confundió el producto con un router de LLMs
  cinco veces seguidas. El [ADR 0027](0027-category-error-and-restoration.md) restauró la
  ontología y el [ADR 0026](0026-pluricellular-ontology.md) la había definido.
- **Qué significa.** No se añaden routers nuevos. Se cambia **lo que mide** el router —las
  features—, no **la arquitectura** del router. `utility_matching` es una política de reparto, no
  un router. La séptima regla de reparto está prohibida por nombre.
- **Cómo se verifica.**

  ```console
  git grep -n "fn nuevo_router\|enum Septimo" -- "crates"
  ```

  Debe devolver cero. Hoy devuelve cero. El marcador `regla_7_organismo_no_orquestador` está en
  `PoliticaDeReparto`, que es donde vive la decisión de reparto.

### Regla 8 · Activación, no solo envío

- **Por qué existe.** El prompt 61 envió cuatro capacidades y solo una estaba en el camino de la
  petición. Los documentos dijeron «4/4 enviadas» y la barra no se movió. El prompt 62 convirtió
  eso en la pregunta correcta: ¿cambia la **respuesta del binario**?
- **Qué significa.** Un ticket no cuenta si solo toca un módulo aislado. El código tiene que
  aparecer en `ingress`, `repartir_en_cascada`, `enviar_payload` o `SubwordTokenizer::encode` por
  defecto, y `metrica_X` tiene que mostrar un delta cuantificado. Si no hay delta, el ticket se
  cierra **falsando la hipótesis con una medición**, nunca con «no aplica».
- **Cómo se verifica.**

  ```console
  git grep -n "\.elige(\|enviar_payload\|encode(" -- "crates/core/hecate-node/src/ingress.rs"
  ```

  Debe encontrar el código nuevo, y la métrica citada en el ticket debe tener su delta. El marcador
  `regla_8_activacion_no_envio` está en la construcción del evaluador de `ingress.rs`, que es el
  punto donde el prompt 62 movió la barra.

### Regla 9 · Un test flaky se arregla, no se marca

- **Por qué existe.** La `v3.6.0` arregló el test de tiempo con mediana de cinco mediciones.
  Marcar `@pytest.mark.flaky` es un test que miente: sigue en verde y ya no comprueba nada.
- **Qué significa.** Mediana, umbral relativo o margen declarado. Nunca `skip` por flakiness.
- **Cómo se verifica.**

  ```console
  git grep -n "@pytest.mark.flaky\|@flaky"
  ```

  Debe devolver cero. Hoy devuelve cero.

### Regla 10 · Hardware bloqueado se documenta, no se simula

- **Por qué existe.** El proyecto nunca ha compilado en ARM64 y no tiene acceso a placas. Simular
  «como si fuera real» es lo que el prompt 54 prohibió después de que tres documentos presentaran
  predicciones con formato de medición.
- **Qué significa.** Si un test de hardware no se puede ejecutar, se documenta la alternativa
  **como tal**. `docs/benchmarks/mla-fp8.md` dice «ruta C: transformers; A y B no existen en
  `llama.cpp`», y eso es honesto.
- **Cómo se verifica — y aquí el prompt se equivoca.** El prompt propone
  `git grep -n "simulado\|como si fuera real"` fuera de `docs/operations/`. Medido: esa búsqueda
  devuelve **8 resultados en `docs/benchmarks/`**, y los ocho son **usos honestos** —«el plano de
  datos es simulado», «el backend es simulado»—, es decir, exactamente la declaración que la regla
  exige. El comando castigaría el comportamiento correcto, y una puerta que castiga lo correcto se
  desactiva en dos semanas.

  La comprobación corregida tiene dos partes:

  ```console
  $ git grep -n "fingimos\|como si fuera real\|damos por medido\|pretendemos que" \
      -- ":!docs/operations/"
  ```

  cero resultados; y **todo documento de `docs/benchmarks/` que diga «simulado» debe contener
  además una de las palabras `no medid`, `no mide`, `declarad`, `bloquead`, `pendiente`**. Hoy:
  cero incumplimientos. La palabra «simulado» no es el delito; el delito es no decirlo. El
  marcador `regla_10_hardware_bloqueado` está en `TransportPolicy::is_optimal()`, que es el sitio
  donde el código se niega a fingir que hay QUIC.

### Regla 11 · El porcentaje real se recalcula con evidencia

- **Por qué existe.** El proyecto ha publicado cifras y luego las ha revisado: la cobertura pasó de
  +17 a +3, y el techo de 37,5 % era del juez sesgado y no de la política. Sin recalcular se
  publica como avance lo que ya se había revisado.
- **Qué significa.** Antes de cada release se recalcula el porcentaje con la fórmula de
  `examples/progress-inputs.json`. **Si una métrica ha bajado, se publica la bajada.** No se
  pospone al release siguiente.
- **Cómo se verifica.**

  ```console
  python scripts/compute-progress.py --quiet
  ```

  El número debe coincidir con el `PORCENTAJE:` declarado en
  [`docs/operations/real-progress.md`](../operations/real-progress.md), con tolerancia de ±2
  puntos. Es el paso 22 de `verify.sh` desde el ticket 1 de este prompt.

---

## Dónde vive cada marca en el código

Seis reglas tienen `#[doc(alias = "regla_X")]`, que es lo que el ticket exige como mínimo. Las
otras cinco viven en `scripts/` o en el propio `verify.sh`, donde un atributo de Rust no existe:

| regla | marca | fichero |
| --- | --- | --- |
| 1 · cero stubs | `#[doc(alias = "regla_1_cero_stubs")]` | `crates/core/mesh-quality/src/quality.rs` |
| 2 · cero CI en la nube | comentario `regla_2_cero_ci_nube` | `scripts/verify.sh` |
| 3 · A/B intercalado | `#[doc(alias = "regla_3_ab_intercalado")]` | `crates/core/hecate-node/tests/four_metrics.rs` |
| 4 · commit y push | comentario `regla_4_commit_y_push` | `scripts/tag-release.sh` |
| 5 · árbol limpio | comentario `regla_5_arbol_limpio` | `scripts/verify.sh` |
| 6 · NCM no se toca | `regla_6_ncm_no_se_toca` en el docstring | `python/hecate/ncm/__init__.py` |
| 7 · organismo, no orquestador | `#[doc(alias = "regla_7_organismo_no_orquestador")]` | `crates/core/mesh-router/src/expert_profile.rs` |
| 8 · activación, no envío | `#[doc(alias = "regla_8_activacion_no_envio")]` | `crates/core/hecate-node/src/ingress.rs` |
| 9 · flaky se arregla | `#[doc(alias = "regla_9_flaky_se_arregla")]` | `crates/core/hecate-node/tests/four_metrics.rs` |
| 10 · hardware bloqueado | `#[doc(alias = "regla_10_hardware_bloqueado")]` | `crates/core/mesh-worker-net/src/transport_quic.rs` |
| 11 · porcentaje con evidencia | `regla_11_porcentaje_con_evidencia` en el docstring | `scripts/compute-progress.py` |

## Lo que este ADR no sabe todavía

- **La regla 8 no se puede comprobar sola.** Que el código esté en `ingress` es mecánico; que la
  métrica muestre delta, no. La puerta comprueba lo primero y exige declarar el `metrica_X` del
  ticket en el mensaje de commit. Lo segundo lo revisa una persona.
- **La regla 3 se comprueba a medias.** Que el arnés intercale es verificable; que dos sesiones
  distintas darían otro número —el motivo de la regla— no se puede comprobar sin repetir la
  medición en dos sesiones, que es justo lo que cuesta medio día.
- **La regla 11 depende de un juicio.** El 21 % del peso del progreso son estimaciones declaradas
  como tales. Recalcular no las vuelve medidas; solo garantiza que nadie las presente como si lo
  fueran.
