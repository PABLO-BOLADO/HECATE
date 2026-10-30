# El reparto fijo del corpus: por qué y cómo

> Ticket 1 del prompt 46. El manifiesto es `examples/ncm-corpus-split.json`; la regla vive en
> `python/hecate/ncm_tokenizer/corpus.py` y se regenera con `python scripts/build-corpus-split.py`.

## 1. El defecto que se corrige

Hasta el prompt 45, los scripts recorrían `README.md` + `docs/**/*.md` **en vivo** y partían con

```python
corte = max(1, int(len(corpus) * fraccion))
validacion = corpus[:: max(1, len(corpus) // corte)][:corte]
```

Ese `len(corpus)` en el paso es la raíz del problema: **el reparto depende de cuántos documentos
haya**. Y como el corpus son los propios documentos del repositorio, **escribir documentación lo
movía**.

Medido el 2026-10-30, al escribir el documento de resultados del prompt 45 y la nota del ADR 0024:

| Corpus | Documentos | `top1_sin_espacio` del checkpoint congelado | Unigram |
| --- | --- | --- | --- |
| Antes de escribir | 114 | 12,34 % | 5,019 |
| Después de escribir | 119 | **10,70 %** | 4,931 |

Sin reentrenar, sin tocar una línea del modelo, sin cambiar el tokenizador. **Un número que cambia
cuando se escribe prosa no es una medida**, y cualquier comparación entre corridas deja de tener
sentido porque cada corrida se midió sobre un texto distinto.

## 2. La regla: cubo derivado del hash de la **ruta**

```text
cubo = int(sha256(ruta)[:8], 16) % 100
cubo < 80        -> train
80 <= cubo < 90  -> validación
cubo >= 90       -> test
```

La propiedad que se gana es exactamente la que faltaba: **la partición de un documento no depende ni
de cuántos documentos haya ni de lo que diga su texto**. Añadir un fichero nuevo le asigna su propio
cubo y **no mueve a nadie más**; editar uno existente tampoco lo mueve a él.

Hay un test que lo fija (`test_anadir_un_documento_no_mueve_a_los_demas`), otro que deja escrito el
defecto antiguo (`test_el_reparto_antiguo_si_se_movia`) y un tercero para la mitad que faltaba
(`test_editar_un_documento_no_lo_mueve_de_particion`).

### La primera versión usaba el contenido, y estaba a medias

Se llegó a implementar `cubo = sha256(texto) % 100`, y es **peor de lo que parece**: arregla que
añadir un documento mueva a los demás, pero **editar un documento lo reasigna a otro cubo**, con un
20 % de probabilidad de cambiar de partición (20 de 100 cubos son validación más test). En un
repositorio que se documenta a diario eso significa que el holdout se vuelve a mover solo, sólo que
de uno en uno en vez de todos a la vez.

Medido al escribir este mismo prompt: cuatro documentos editados (`README.md`,
`docs/targets.md`, `docs/adr/0020-ncm-decision.md`, `docs/adr/README.md`) y dos nuevos
invalidaron el manifiesto y obligaron a **repetir la matriz entera** con el criterio corregido.

La ruta es estable por construcción: escribir prosa no la cambia. El contenido se sigue guardando
en el manifiesto (`sha256`) para **detectar** ediciones, pero no decide la partición.

### Por qué hash del contenido y no del nombre, cuando el cubo sí usa el nombre

El contenido es lo que el modelo ve, y por eso se guarda su huella: sirve para que una edición no
pase desapercibida. Lo que **no** puede hacer es decidir la partición, por lo dicho arriba.

Del nombre se usa la **ruta relativa completa**, no el nombre suelto: mover un fichero entre
carpetas es una decisión de organización y sí debe poder cambiar su cubo; corregir una errata
dentro no.

### Por qué los primeros 4 bytes y no los últimos

Los dos extremos de un SHA-256 son igual de uniformes. Se leen los primeros porque es lo que hace
cualquiera al comprobarlo a mano: `int(h[:8], 16) % 100`.

## 3. Qué contiene el manifiesto

Cada entrada guarda **ruta, sha256 y cubo** de cada documento, en las tres listas. Guardar la huella
del contenido no es decorativo: permite que `--check` detecte un documento **editado** desde que se
fijó el split, en vez de dejarlo pasar desapercibido.

Los recuentos actuales:

| Partición | Documentos |
| --- | --- |
| `train` | 102 |
| `validacion` | 14 |
| `test` | 10 |
| **total** | **126** |

El reparto real se aparta del 80/10/10 nominal (102/14/10 es 81,0/11,1/7,9) porque lo dicta el hash,
no un porcentaje. Es deliberado: **forzar los porcentajes exigiría reasignar documentos cuando el
recuento cambia**, que es exactamente el defecto que se está corrigiendo.

## 4. Por qué el reparto es por documento y no por línea

Partir por líneas metería trozos del mismo párrafo en `train` y en `validación`. El modelo vería en
validación media frase que ya leyó, y la cifra saldría alta sin que haya generalizado nada. Es la
misma razón por la que un split de series temporales se corta por fecha y no al azar.

Dentro de un documento, además, las ventanas de 128 tokens son **independientes** (la atención del
fragmento es causal), así que un documento de `train` no filtra contexto a uno de `validación`.

## 5. Por qué el manifiesto vive en `examples/` y no en `data/`

`/data/` está en `.gitignore` (línea 63) porque guarda checkpoints y vocabularios **regenerables**.
Un manifiesto que **define qué se mide** no es regenerable: si se pierde, las cifras publicadas
dejan de ser reproducibles. Va donde ya viven los contratos versionados (`model-zoo.json`,
`metrics.json`), que es `examples/`.

Hay un test que lo comprueba (`test_el_manifiesto_esta_versionado_y_no_ignorado`), porque el prompt
pedía `data/corpus-split.json` y esa ruta **nunca se habría versionado**.

## 6. Cómo se usa

```bash
python scripts/build-corpus-split.py           # escribe el manifiesto
python scripts/build-corpus-split.py --check   # verifica sin escribir
```

`--check` comprueba estas condiciones y nombra el fichero culpable:

- **cobertura**: todo documento del árbol está en el manifiesto,
- **disjunción**: ninguna ruta está en dos particiones,
- **coherencia**: el cubo guardado es el que dicta la ruta, y la partición se corresponde con el
  cubo — se re-deriva de la ruta, no del contenido, porque la ruta es lo que decide,
- **integridad**: la huella del contenido coincide con la del fichero. No decide la partición; sólo
  avisa de que el texto cambió desde que se fijó el split.

## 7. Lo que este ticket cambia en las cifras publicadas

**Las cifras del prompt 45 no son comparables con las de este prompt sobre el papel.** Al fijar el
reparto, `validación` pasó de ser «el 20 % alterno de 119 documentos» a ser «los documentos cuyo hash
de ruta cae en los cubos 80–89». Son conjuntos distintos, así que el 10,70 % y el número que se mida
aquí **no se restan** salvo que se recalculen ambos con el manifiesto nuevo.

Por eso el prompt 46 recalcula el congelado sobre el manifiesto fijo antes de comparar nada: es la
única forma de que la comparación signifique algo. Y por eso, al corregir la regla a mitad del
prompt, la matriz de cuatro celdas se **repitió entera** sobre el manifiesto definitivo en vez de
mezclar cifras de dos repartos.

## 8. Lo que este ticket no arregla

- **`docs/benchmarks/*.md` sigue formando parte del corpus**, y son documentos de resultados. Incluir
  resultados en el texto de entrenamiento es una debilidad conocida. Se mantiene por no añadir una
  segunda variable al mismo tiempo; queda declarada.
- **El tamaño del split sigue cambiando** al añadir documentos (el `total` sube), aunque la
  pertenencia de cada uno no. Eso es inevitable y se declara en cada informe.
- **`scripts/train-ncm-tokenizer.py` y `scripts/train-ncm-head-v2.py` siguen con el reparto
  antiguo.** Adaptarlos obligaría a reentrenar el tokenizador (120 s) y la cabeza (6,5 min) y a
  invalidar todas las cifras de los prompts 44 y 45. Se deja como deuda explícita: el prompt 46
  sólo necesita que el **transformer** y su evaluador sean comparables.
