# Baseline del prompt 59: el estado de partida era rojo, y no lo sabíamos

> Ticket 1 del prompt 59. **`e48740c` publicaba una cifra falsa.** `verify.sh` en esa punta
> **fallaba** en el paso 15, no estaba en verde. Este documento lo deja escrito antes de tocar nada
> más.

## Lo que el prompt daba por verificado

```text
HEAD == origin/main == e48740c, sin tag nuevo desde v3.7.0.
verify.sh 20/20; check_metrics.py y check_versions.py exit 0.
1236 tests Rust + 671 Python, 201 docs, 37 ADR, árbol limpio.
```

## Lo que hay de verdad

| Comprobación | Declarado en el prompt | Medido ahora | Estado |
| --- | --- | --- | --- |
| `HEAD == origin/main` | `e48740c` | `e48740c` = `e48740c` | ✅ |
| Árbol limpio | limpio | limpio | ✅ |
| `count-tests.sh` | 1236 / 671 / 201 docs | **1236 / 671 / 202 docs** | ⚠ **el prompt se queda corto en un doc** |
| `check_metrics.py` | exit 0 | exit 1 | ❌ |
| `check_versions.py` | exit 0 | exit 0 | ✅ |
| `verify.sh` | **20/20** | **falla en el paso 15** | ❌ |

### La salida literal del fallo

```text
[15/20] métricas · las cifras publicadas coinciden con el recuento
  x STATUS.md: cifras desactualizadas en documentos
      «documentos»: dice '| Documents | **201**', debería decir '| Documents | **202**'

Deriva de cifras detectada. Corrígela con: bash scripts/count-tests.sh && python scripts/sync_metrics.py

VERIFICACIÓN FALLIDA (código 1, paso 15/20)
```

## La causa: la trampa que ya estaba escrita en la memoria del proyecto

`count-tests.sh` cuenta documentos con `git ls-files`, que lee **el índice, no el disco**. La
secuencia del prompt 58 fue:

1. Escribir `docs/benchmarks/ncm-entropy-final.md` (documento 202).
2. Ejecutar `count-tests.sh` → cuenta **201**, porque el fichero aún no está en el índice.
3. `sync_metrics.py` → propaga 201 a `STATUS.md`, `README.md`, `targets.md`.
4. `verify.sh` → **pasa**, porque todo dice 201 de forma consistente. La puerta compara lo publicado
   con lo publicado.
5. `git add -A` → el documento entra en el índice. Ahora hay **202**.
6. `git commit` → **se publica un commit que declara 201 con 202 en el árbol.**

`check_metrics.py` **sí** habría detectado la incoherencia, pero después del commit, no antes. Y en
ese momento ya estaba publicado.

**Esto no es un fallo de la puerta de métricas: es un fallo de orden de operaciones.** La puerta
hace lo que dice; el número se contó cuando aún no era verdad.

## El guardián que faltaba

`count-tests.sh` **se niega a contar** si hay `.md` bajo `docs/` que no están versionados:

```text
$ printf '# probe\n' > docs/adr/9999-probe-guard.md
$ bash scripts/count-tests.sh
  ! hay 1 documento(s) bajo docs/ sin versionar:
        docs/adr/9999-probe-guard.md
x añádelos con `git add` antes de contar, o el recuento que publiques será falso
```

Comprobado en las dos direcciones: con la sonda presente falla y nombra el fichero; sin ella cuenta
202 y termina bien. Un guardián que no se ha visto fallar no es un guardián.

## Lo que se arregla en este ticket

- `examples/metrics.json` y los documentos derivados pasan a **202 documentos**, que es el número
  real del árbol en `e48740c`.
- `count-tests.sh` gana el guardián de arriba.
- `scripts/tmp-drift.sh`, un diagnóstico temporal que se colaró en el commit `e48740c` por el mismo
  `git add -A`, se sustituye por `scripts/check-corpus-drift.sh`: un instrumento con argumento,
  documentación y salida legible. La receta estaba pegada dentro de
  `docs/benchmarks/ncm-entropy-final.md`; ahora es un script que responde *cuáles* de los dieciséis
  documentos cambiaron y desde qué commit, que es la pregunta que sigue a «la puerta falla».

## Lo que este baseline **no** cambia

Ninguna cifra medida. Los 2,717 bits/byte del NCM —medidos sobre los 16 documentos de
`examples/ncm-test-manifest.txt`—, el −1,6 % del fallback y el +49,9 % de la política con
referencia se midieron sobre el árbol real y siguen siendo ciertos. Lo que estaba mal era la
**cuenta de documentos publicada**, no los resultados.

## Reproducir

```bash
bash scripts/count-tests.sh
.venv/Scripts/python.exe scripts/sync_metrics.py
.venv/Scripts/python.exe scripts/check_metrics.py    # ahora exit 0
bash scripts/verify.sh                              # ahora 20/20
```
