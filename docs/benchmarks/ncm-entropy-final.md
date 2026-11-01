# La cifra del NCM, una sola vez y con fecha

> Ticket 9 del prompt 58. **`2,731 bits/byte`**, +21,8 % sobre bz2, sobre los **16 documentos** de
> `examples/ncm-test-manifest.txt`. Esta es la cifra. Las demás son historia y están fechadas.

## La cifra

| Compresor | Bytes | bits/byte |
| --- | ---: | ---: |
| **NCM** | **42 217** | **2,731** |
| bz2 | 53 959 | 3,491 |
| lzma | 55 716 | 3,604 |
| zlib | 55 969 | 3,621 |

**Total original: 123 662 bytes** en 16 documentos. Mejora sobre el mejor clásico (bz2):
**+21,8 %**.

Reproducible con:

```bash
python scripts/measure-ncm-entropy.py --json examples/ncm-entropy.json
```

## La cifra se movió otra vez, y esta vez **sin que entrara ni saliera ningún documento**

El manifiesto congelado tiene 16 rutas. La medición publicada en el prompt 57 daba **2,720** sobre
16 rutas. Ahora da **2,731** sobre las mismas 16. La diferencia es de 172 bytes.

**Por qué.** El manifiesto congela **qué documentos** entran en `test`, no **qué contienen**. Cinco
de los dieciséis cambiaron de texto durante el prompt 58:

```text
docs/adr/0027-category-error-and-restoration.md
docs/adr/0035-diagnosis-revised.md
docs/benchmarks/coverage.md
docs/benchmarks/inventions-ab-v39.md
docs/operations/volume-verdict-v39.md
```

Los cinco recibieron la nota de coherencia del ticket 4, y el ADR 0035 además la enmienda del
ticket 5. Se comprueba con un script, que responde **cuáles** y **desde qué commit**:

```bash
scripts/check-corpus-drift.sh          # desde la medición registrada en el JSON
scripts/check-corpus-drift.sh <commit> # desde un commit concreto
```

La puerta de release (`check-release-gate.py`) dice *«la cifra está desactualizada»* comparando
SHA-256; este script dice *«cambiaron estos cinco, y por estos commits»*, que es la pregunta
siguiente.

**Ninguno de los cinco entró ni salió del conjunto, y el codificador no cambió.** La cifra se movió
igual. Ésa es la lección: congelar la lista no congela la cifra.

## Lo que se hizo para que no vuelva a pasar en silencio

`examples/ncm-entropy.json` guarda ahora, por documento, el **SHA-256** de los bytes que se
codificaron (`sha256` en cada fila) además del tamaño, los tokens y los cuatro compresores. Y
declara `"manifiesto": "examples/ncm-test-manifest.txt"`.

Con eso, cualquier medición futura se puede contrastar contra la anterior **documento a documento**:
si el hash de uno cambia, se sabe cuál, y se sabe que la diferencia de bits/byte viene de ahí y no
del modelo. Antes había que descubrirlo a mano, que es como se descubrió ésta.

## Lo que esta cifra **no** dice

1. **No dice que la NCM comprima mejor que bz2 en general.** Dice que comprime mejor sobre **estos
   dieciséis documentos**, que son documentación técnica de este repositorio en castellano. Un
   corpus distinto daría otra cosa, y el ADR 0025 ya cerró la puerta de «la NCM como motor de
   lenguaje».
2. **No es una medida del pipeline completo del ADR 0027.** Mide la distribución del modelo dentro
   de un codificador aritmético. El pipeline con tokenizador y cuantización es otra pregunta y sigue
   perdiendo contra zstd.
3. **No es rápida.** El codificador es Python puro y tarda del orden de segundos por documento.
   Sirve para medir y archivar, no para un camino caliente.

## Las cifras anteriores, fechadas para que nadie las compare

| Valor | Cuándo | Sobre qué | Por qué no se compara |
| ---: | --- | --- | --- |
| 2,683 | prompt 45 | 3 documentos de `docs/research/` | **contaminada**: dos de los tres estaban en `train` |
| 2,666 | prompt 55 | 13 documentos | conjunto distinto |
| 2,678 | prompt 57 | 14 documentos | conjunto distinto |
| 2,720 | prompt 57 | 16 documentos, otro texto | mismo tamaño, **cinco documentos con contenido distinto** |
| **2,731** | prompt 58 | 16 documentos del manifiesto | **la vigente** |

Están todas en `docs/benchmarks/ncm-entropy.md` y en `docs/benchmarks/ncm-corpus-frozen.md`, que se
conservan sin borrar. Lo que cambia es lo que se puede afirmar con ellas: sólo la última describe un
conjunto que está en el repositorio y se puede reconstruir.

## La puerta que lo vigila

`scripts/check-release-gate.py` (paso 20 de `verify.sh`) exige que todo documento que publique una
cifra en bits/byte cite `examples/ncm-test-manifest.txt` o esté exento con una razón escrita. Seis
documentos no lo hacían, y este informe lo hace desde su primera línea.

`tests/python/test_ncm_entropy_final.py` comprueba que **este documento y
`examples/ncm-entropy.json` dicen el mismo número**. Si alguien re-mide y no actualiza la página, o
al revés, el test falla. Es la forma de que «una sola cifra» sea una propiedad comprobada y no una
intención.
