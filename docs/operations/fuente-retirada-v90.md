# La cabecera de `policies-ab-v39.json`, citada literal (T13)

- **Ronda**: 90 · **Fase**: 1 · **Reglas**: R136, R137

**Este documento no argumenta: cita.** El defecto no lo encontró una revisión, lo encontró leer una
cabecera que llevaba cinco rondas publicada.

## El fichero y su fecha

```bash
git log -1 --format='%h %ad %s' --date=short -- examples/policies-ab-v39.json
```

```
a9cbd43 2026-11-01 docs: veredicto del volumen, A/B de politicas y decision de release (tickets 31-34)
```

`a9cbd43` es el **último commit de la ronda 57** y está contenido en `v3.8.0`. Es decir: el fichero se
selló al cerrar la ronda 57, el **1 de noviembre de 2026**, y no se ha vuelto a tocar desde entonces.

## Las cinco primeras claves, sin recortar

```bash
sed -n '1,8p' examples/policies-ab-v39.json
```

```json
{
  "generado_por": "scripts/measure-policies-ab.py",
  "juez": "sentence-transformers/all-MiniLM-L6-v2 (coseno, corte 0,7)",
  "nota_sobre": "notas de examples/emergence-rescored.json",
  "tiempos_y_tokens": "generacion original de v3.6.0, NO repetida",
  "advertencia": "utility_matching no aparece: su seleccion vive en Rust y no esta exportada",
```

**Dos de esas cinco líneas son la confesión.**

| clave | valor literal | qué declara |
| --- | --- | --- |
| `juez` | `sentence-transformers/all-MiniLM-L6-v2 (coseno, corte 0,7)` | un juez de **una componente**, por **similitud de coseno** |
| `tiempos_y_tokens` | `generacion original de v3.6.0, NO repetida` | los tiempos y los tokens **no se volvieron a medir** |

## Las dos fechas que hacen el daño

```bash
git log -1 --format='v3.6.0 = %h %ad' --date=short v3.6.0
```

```
v3.6.0 = 838b593 2026-10-31
```

- La generación de la que salen los tiempos es del **31 de octubre de 2026** (`v3.6.0`), **un día
  anterior** al fichero que los publica.
- El fichero se cerró el **1 de noviembre** (`a9cbd43`), al final de la **ronda 57**.
- La ronda actual es la **90**. Son **33 rondas** de antigüedad para la nota y **39** para los tiempos.
  El script las calcula: no se cuentan a mano.

## El segundo fichero, que nadie había mirado

```bash
.venv/Scripts/python.exe -c "import json;d=json.load(open('examples/intelligence-scaling.json'));print(d['juez']);print(d['fecha'])"
```

```
sentence-transformers/all-MiniLM-L6-v2
2026-11-04
```

**El mismo juez de una componente**, en un fichero del **4 de noviembre** (ronda 72), alimentando
cuatro ítems más. Se selló dos rondas después de que el proyecto ya lo hubiera declarado inservible.

## Lo que esta cabecera prueba y lo que no

**Prueba** que el fichero declara sus dos instrumentos y que ninguno es el vigente.

**No prueba** que el trabajo de la ronda 57 estuviera mal. El A/B de políticas se midió con el
instrumento que había, y así se publicó. Lo que falla no es la ronda 57: es que **nadie volvió a mirar
de dónde leía la fórmula** durante cinco rondas, porque ningún artefacto obligaba a declarar su edad.
Eso es lo que cierra R137.
