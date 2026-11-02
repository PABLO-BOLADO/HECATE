# ADR 0055 — Cero tickets huérfanos: el inventario se ejecuta, no se escribe

- **Estado**: aceptado
- **Fecha**: 2026-11-02
- **Versión**: `v4.0.0` → `v4.0.1`
- **Cierra**: las reglas 29, 30, 31 y 32 del prompt 70
- **Instrumento**: [`scripts/build-ticket-inventory.py`](../../scripts/build-ticket-inventory.py) y
  [`scripts/audit-tickets.py`](../../scripts/audit-tickets.py)
- **Informe**: [`ticket-audit.md`](../operations/ticket-audit.md)

## Contexto

El prompt 69 cerró con «121 tickets heredados, 71 resueltos, 11 trabajos». El prompt 70 afirma «158
tickets». **Las dos cifras son incompatibles** y ninguna de las dos se puede ejecutar.

Contadas desde la fuente, que son los títulos de los prompts originales:

| prompt | tickets |
| --- | ---: |
| 64 | 32 |
| 65 | 16 |
| 66 | 10 |
| 67 | 31 |
| 68 | 32 |
| 69 | **30** (no 32) |
| **heredados** | **151** |

Los 151 son los que existen. El 158 del enunciado sale de sumar 121 + 37 «de P69», y el prompt 69 tuvo
**30**. Los 7 que sobran no son un detalle: son la diferencia entre un inventario que cuadra y uno que
se acerca.

Y el problema de fondo no es el número, es el método. Hasta ahora un ticket se cerraba **escribiendo**
«cerrado» en un documento. Eso es una promesa.

## Decisión

### Regla 29 · Cuatro estados, y un verificador que se ejecuta

Cada fila del inventario declara uno de cuatro estados excluyentes:

- `cerrado` — existe el artefacto **y el verificador pasa**;
- `falsado` — existe la medición y la hipótesis no se cumple;
- `eliminado_con_ADR` — no se construye, y un ADR lo declara;
- `abierto_con_dueno` — está en `backlog.md` con dueño y fecha.

Una fila cuyo verificador falla **no es cerrada: es huérfana**, y con una sola no hay release.

### Regla 30 · El verificador es una orden de shell

No una descripción. `audit-tickets.py` ejecuta las 151 con plazo de 5 s y en paralelo, y publica el
resultado de cada una. La derivación del verificador está en el generador y **se niega a inventarlo**:
si una fila no cita una ruta, un ADR, un commit o una métrica, el generador **falla** en vez de
escribir un `true` que pasaría siempre. Siete filas cayeron en ese caso y se declararon a mano, con su
razón escrita en el código.

### Regla 31 · El release exige inventario cerrado

`v4.1.0` solo si hay **0 huérfanos** y **≥1 vía cumplida con inferencia real o `uname -a` de placa**.
Si el inventario está cerrado pero ninguna vía cumple, se emite `v4.0.1`. Si hay huérfanos, no hay
release. **Se premia el cierre verificado, no el volumen.**

### Regla 32 · Abrir exige cerrar

El backlog no crece, rota. Abrir un ticket exige cerrar, falsar o eliminar uno en el mismo commit.

## Verificación

El paso **25** de `verify.sh` ejecuta `check-rules.py --solo-huerfanos`, que a su vez ejecuta el
auditor completo. Falla si hay un huérfano o si el auditor no puede correr.

**Control negativo probado** (es lo que separa un gate de un adorno): cuatro filas falsas con
verificadores que no pueden pasar —ruta inexistente, ADR inexistente, commit inexistente, fila de
backlog inexistente— y una buena. Resultado: las cuatro salen `huerfano` y la buena `cerrado`. El gate
caza.

## Consecuencias

- **Lo que se gana**: la primera cifra del proyecto que no se puede escribir sin que sea verdad. Si
  mañana alguien borra el ADR 0048, sus quince tickets aparecen huérfanos y la puerta se cierra.
- **Lo que se pierde**: la comodidad de cerrar un ticket con una frase. Es lo que había que perder.
- **Riesgo asumido**: un verificador puede pasar por el motivo equivocado (`test -e` sobre una ruta que
  existe pero ya no dice lo que decía). Se mitiga con la revisión del prompt 69, que comprobó fila a
  fila el contenido, y se declara: la puerta comprueba **existencia**, no corrección semántica.

## Nota sobre el número

El inventario tiene **151** filas, no 158. El documento lo dice en la cabecera del informe y aquí. Un
recuento que se ajusta al enunciado en vez de a la fuente es exactamente el defecto que este ADR
persigue.
