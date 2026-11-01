# El corpus del NCM, congelado: la cifra deja de moverse

> Ticket 1 del prompt 58. Cierra una grieta que se abrió **tres veces** en un solo prompt.

## El defecto

En el prompt 57, el conjunto de `test` se movió tres veces sin que nadie lo pretendiera:

| Momento | Documentos en `test` | NCM | Ventaja sobre bz2 |
| --- | ---: | ---: | ---: |
| v3.8.0 (`04be4f7`) | 13 | 2,666 | +23,1 % |
| tras `docs/adr/0035` | 14 | 2,678 | +22,9 % |
| tras los documentos de cierre | 16 | 2,720 | +22,2 % |

La causa: el cubo es `sha256(ruta) % 100` y `[90, 100)` es `test`. **Un `.md` nuevo tiene un 10 % de
probabilidad de caer en test**, y cuando cae, cambia el conjunto de prueba y con él todas las cifras
del NCM.

Una cifra que se mueve porque alguien escribió documentación no es una medida.

## La corrección

`examples/ncm-test-manifest.txt`: **las 16 rutas del conjunto de test, explícitas y versionadas.**

La regla pasa a ser:

```text
test            = la lista del manifiesto                    (16 rutas, congeladas)
cubo < 80       -> train
80 <= cubo < 90 -> validacion
cubo >= 90 y NO en el manifiesto -> train
```

La última línea es la que importa: **un documento nuevo nunca entra en test**, aunque su hash diga
que sí. Va a `train` y no a `validación` porque la banda `[80, 90)` es la que usaron las cifras de
validación ya publicadas, y mantenerla intacta las deja comparables.

## Una premisa del ticket era falsa, y se corrige

El ticket pedía `data/ncm-test-manifest.txt`. **`/data/` está en `.gitignore`** (línea 63) y no tiene
ni un fichero versionado:

```text
$ git ls-files data/
(vacío)
```

Un manifiesto ahí **no viajaría con el repositorio**. Cualquier clon llegaría sin él, el split
volvería a depender del hash, y el defecto reaparecería en la primera medición desde otra máquina.

Va a `examples/`, junto al manifiesto que ya existe, por la misma razón que el módulo documenta
desde el prompt 46: *«lo que define qué se mide no es regenerable»*.

## La prueba

No basta con afirmar que un documento nuevo no entra en test. Se ejecutó:

```text
1. Se creó docs/adr/9999-temporal-prueba.md
2. python scripts/build-corpus-split.py
     train        161 documentos   (era 160: el nuevo cayó aquí)
     validacion    21 documentos
     test          16 documentos   (sin cambios)
3. python scripts/measure-ncm-entropy.py
     documentos: 16
     ncm 41055 B  2.720 bits/byte
```

**Misma cifra, mismo conjunto, con un documento más en el árbol.** El fichero de prueba se retiró
después y el recuento volvió a 197.

## Los tests

`tests/python/test_corpus_frozen.py` — 10 tests:

| Test | Qué fija |
| --- | --- |
| `test_el_manifiesto_congelado_existe_y_esta_versionado` | Que está en `examples/` y no en `data/`, con el motivo escrito |
| `test_el_test_actual_es_exactamente_el_congelado` | El árbol coincide con el fichero, sin sobras |
| `test_un_documento_nuevo_nunca_entra_en_test` | Barrido por todos los cubos, incluidos los de `[90, 100)` |
| `test_los_cubos_del_rango_de_test_van_a_train_si_no_estan_congelados` | La decisión de mandarlos a `train` |
| `test_sin_manifiesto_se_comporta_como_antes` | Compatibilidad con llamadores antiguos |
| `test_congelar_es_idempotente` | Congelar dos veces da el mismo fichero |
| `test_un_documento_nuevo_no_cambia_el_test_de_los_demas` | De extremo a extremo sobre un árbol sintético |
| `test_un_cubo_fuera_de_rango_es_un_error` ×3 | No se inventa una partición imposible |

El segundo y el séptimo son la puerta: si alguien vuelve a hacer que el test dependa del hash,
fallan.

## La cifra definitiva del NCM

```text
ncm   41055 B   2.720 bits/byte
lzma  54504 B   3.611 bits/byte
bz2   52771 B   3.496 bits/byte
zlib  54703 B   3.624 bits/byte

la NCM frente al mejor clásico: +22,2 %
```

**Esta es la cifra citable a partir de ahora**, porque su conjunto de prueba ya no puede cambiar sin
una decisión explícita. Cualquier cifra del NCM que no declare estos 16 documentos es provisional.

## Lo que no se ha hecho

- **No se ha congelado `validación`.** Solo `test`. La banda `[80, 90)` sigue siendo dinámica, así
  que las cifras de validación todavía pueden moverse al añadir documentos. Se deja así porque el
  defecto medido era del conjunto de prueba, y congelar todo a la vez habría ocultado cuál de los dos
  estaba roto.
- **No se ha re-entrenado nada.** El manifiesto congela qué se mide, no lo que el modelo sabe.

## Reproducir

```bash
.venv/Scripts/python.exe scripts/build-corpus-split.py --congelar-test   # solo una vez
.venv/Scripts/python.exe scripts/build-corpus-split.py
.venv/Scripts/python.exe scripts/build-corpus-split.py --check
.venv/Scripts/python.exe -m pytest tests/python/test_corpus_frozen.py -q
```
