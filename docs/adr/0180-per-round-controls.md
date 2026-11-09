# ADR 0180 · Los controles de ronda se resuelven por ronda, no por ruta fija

- **Fecha**: ronda 90 · **Estado**: aceptado
- **Reglas afectadas**: R124, R127, R128, R129, R131, R132
- **Descubierto por**: escribir el presupuesto de la fase 3 y ver que R124 seguía leyendo el de la
  ronda 88.

## 1 · El hecho

Al instalar `docs/operations/presupuesto-generacion-v90.md` (430 generaciones, bajo el techo de 500),
la comprobación de R124 siguió contestando:

```
. presupuesto: 360 generaciones declaradas (limite 500)
```

**360** no estaba en ningún documento de la ronda 90. Venía de
`docs/operations/presupuesto-generacion-v88.md`, porque la regla tenía la ruta escrita a mano:

```python
crudo = _texto("docs/operations/presupuesto-generacion-v88.md")
```

Buscando el alcance del problema, el anclaje no era uno:

| regla | leía | ronda del artefacto |
| --- | --- | ---: |
| R124 | `presupuesto-generacion-v88.md` | 88 |
| R127 | `cadencia-v88.md` | 88 |
| R128 | `cadencia-v89.md` | 89 |
| R129, R131, R132 | `LEDGER = "rounds/v89/ledger.json"` | 89 |

Consecuencia: durante toda la ronda 90, **los pasos de la puerta que comprueban la cadencia, el orden
de las fases, el techo de tickets y el libro de obra validaban el libro de la ronda 89**, que estaba
cerrado y completo. Daban verde. Sobre trabajo que no comprobaban.

Es la misma forma que el ADR 0179 acaba de documentar para R135, pero sobre **el propio libro de
obra**: un control que existe y no gobierna la ronda en curso.

## 2 · Por qué no se arregla escribiendo la ruta nueva

Cambiar `v89` por `v90` en cinco sitios resuelve hoy y **reproduce el defecto en la ronda 91**, con la
agravante de que entonces nadie se acordará de por qué está escrito así. Es el bucle que ha mantenido
el problema: cada ronda copia las rutas de la anterior.

## 3 · El arreglo

Dos funciones nuevas, y una sola fuente para el número de ronda:

```python
def _ronda_vigente() -> int:
    """El número de la ronda más reciente que tiene ledger en `rounds/`."""


def _doc_de_la_ronda(plantilla: str, por_omision: str) -> str:
    """La ruta del artefacto de esta ronda, o la histórica si esta ronda aún no lo tiene."""
```

`_ledger()` pasa a resolver con `_doc_de_la_ronda("rounds/v{r}/ledger.json", LEDGER)`, y R124, R127 y
R128 resuelven igual sus documentos.

El **retroceso es deliberado y tiene dos motivos**:

1. **Una ronda pasada tiene que seguir siendo verificable** con su propio documento. Si el
   resolvedor devolviera siempre la ronda máxima, re-ejecutar la puerta sobre un commit antiguo en un
   worktree (R122) leería documentos que en ese commit no existían.
2. **Una ronda en curso no puede romper la puerta** por no haber escrito todavía el artefacto que la
   puerta le va a pedir. El orden de la ronda es: primero el artefacto, después la comprobación; el
   retroceso mantiene la puerta verde mientras el artefacto llega, y **no la deja muda**: `_rama_ausente`
   nombra la ruta de la ronda vigente, que es la que hay que crear.

`_ronda_vigente()` devuelve `0` si no hay ningún ledger, y entonces todo cae en la rama de «artefacto
ausente» — el estado honesto.

## 4 · El segundo defecto, encontrado al arreglar el primero

Ya que R124 iba a leer el documento de la ronda 90, había que ver **cómo** sumaba. Sumaba la segunda
columna de todas las filas. En el documento de la ronda 88 eso funcionaba **por casualidad**: su fila
`| **total** | **360** |` no parsea porque el número va en negrita, y la suma de sus tres filas de
120 daba justo 360.

En cuanto el presupuesto se escribe como se debe —`2 configuraciones × 5 repeticiones × 43
generaciones`— la suma no significa nada:

| qué se suma | resultado | qué es |
| --- | ---: | --- |
| los ejes de la tabla del v90 | 1 770 | basura: los ejes no son aditivos |
| los factores | 50 | basura: los factores se multiplican |
| **el total declarado** | **430** | lo que el documento dice |

Es literalmente lo que el enunciado de la ronda prohíbe: *no se suma el máximo de cada ítem como si
fuera simultáneo*. La regla lo estaba haciendo.

El arreglo: el total se **lee** de una fila que lo declare (`| **total…** | 430 |`); la suma queda como
respaldo para los documentos que no lo traen, y **el mensaje dice cuál de las dos vías se usó**:

```
. presupuesto: 430 generaciones declaradas (limite 500)
```

Esa palabra —`declaradas` frente a `sumadas de sus filas`— es la diferencia entre un control que sabe
lo que está haciendo y uno que acierta por suerte.

## 5 · Lo que se verificó

| comprobación | resultado |
| --- | --- |
| R124 con el presupuesto de v90 | 430 · verde |
| R127 con `cadencia-v90.md` | 6 filas de fase · verde |
| R128 con las 8 fases del ledger v90 | verde, y **antes fallaba** pidiendo filas que el documento de la 89 no tenía |
| R129, R131, R132 contra el ledger v90 | verde (78 tickets, 8 fases) |
| `check-rules.py` completo | 12 de 12 |
| `autoprueba-reglas-v90.py` | 9 negativos y 7 positivos |

**R128 falló de verdad en cuanto se cambió el ledger**, y eso es la prueba de que el arreglo muerde:
con `cadencia-v89.md` y el ledger de la ronda 90, la regla pedía una fila por cada una de las 8 fases
y el documento de la 89 solo tenía 6. Se escribió `cadencia-v90.md` con sus 8 fases y volvió a verde.

## 6 · Lo que este ADR no cambia

- **Ningún umbral.** El techo de 500 (R124) y los 90 tickets (R132) siguen igual.
- **Ninguna regla se relaja.** Se sustituye una ruta fija por una resolución, y una suma por una
  lectura; las dos cosas hacen la comprobación **más** estricta sobre la ronda en curso.
- **Los documentos de las rondas 87 a 89 no se tocan.** El retroceso los deja legibles.

## 7 · Verificación

```bash
python scripts/check-rules.py --solo-presupuesto-generacion
# . presupuesto: 430 generaciones declaradas (limite 500)

python scripts/check-rules.py --solo-commit-fase
# . commit por fase: 8 fases declaradas, sha en las cerradas, HECATE_FAST prohibido

python scripts/check-rules.py
# las 12 comprobaciones en verde
```
