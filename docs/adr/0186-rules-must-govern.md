# ADR 0186 · Una regla que no gobierna se ejecuta o se retira (R145)

- **Fecha:** 2026-11-10
- **Estado:** Aceptado
- **Ronda:** 91
- **Reglas:** R145 (nueva), R136, R1
- **Relacionado:** [0149](0149-formula-respects-control.md), [0174](0174-no-retired-instrument.md),
  [0181](0181-techo-estructural.md)

## Contexto

La ronda 90 creó **R136**: *«ningún ítem de la fórmula se alimenta de un instrumento retirado»*. Y el
mismo ADR que la estrena —el 0181— **admite siete ítems que la incumplen**:

| ítem | peso |
| --- | ---: |
| `calidad_del_banco` | 4,00 |
| `tokens_por_tarea` | 3,00 |
| `latencia_p50` | 6,00 |
| `acierto_del_banco` | 2,00 |
| `calibracion` | 4,00 |
| `cobertura_de_categorias` | 2,00 |
| `robustez_en_dificil` | 4,00 |
| **7 ítems** | **25,00 pts (peso 0,25)** |

**Una cuarta parte de la fórmula se alimenta de un instrumento que su propia regla prohíbe.** El gate
tiene el paso, el paso pasa, y el árbol lo incumple. Es el patrón del ADR 0149 —*un control que existe y
no gobierna no es un control*— con una regla en lugar de un campo.

### Por qué pasó, y por qué es peor que un descuido

El mecanismo es este: R136 se escribió **con el diseño de dos ramas** que usan casi todas las reglas del
proyecto —si el artefacto existe, se valida; si no, se declara el hueco con su comando—. R136 se escribió
como «este ítem no puede estar retirado», y como **ningún artefacto declaraba la retirada**, el check
daba verde. El defecto no es que la regla esté mal escrita: es que **su condición de fallo era
inalcanzable con los datos que existían**, porque el campo que la haría saltar no lo escribía nadie.

Un gate verde **no es** evidencia de que se cumple. Es evidencia de que el gate no encontró cómo fallar.

## La decisión

> **Toda regla nueva entra en el gate con su comprobación, y esa comprobación se ejecuta contra el árbol
> real en la misma ronda que crea la regla. Si el árbol la incumple, la ronda no cierra sin decidir: se
> corrige el árbol o se retira la regla con ADR.**

### Las tres condiciones

1. **Ejecución en la ronda que crea.** Una regla que se estrena y no se ejecuta deja al árbol en un
   estado que nadie ha mirado. Si el árbol real la incumple el día uno, eso **es** el resultado de la
   ronda y va al acta con esa palabra.
2. **Prohibido el estado «pendiente».** *«Queda pendiente para la ronda siguiente»* es la forma cortés
   de decir que la regla no gobierna. Se corrige o se retira.
3. **El recuento se publica**: `reglas_creadas | reglas_que_gobiernan | reglas_que_no`. Un número que
   nadie cuenta es un número que nadie sabe.

### El control que faltaba: probar la regla contra un caso malo

Una regla cuya condición de fallo es inalcanzable **pasa siempre**. La defensa no es leerla mejor: es
**fabricar el caso malo** y comprobar que se pone rojo. Es lo que ya hace `test-negative-control.py`
para seis reglas, y lo que R145 extiende a todas las nuevas: cada una se prueba **a la inversa**.

## Lo que este ADR **no** hace

- **No corrige R136 en esta fase.** La fase 4 (T49/T50) decide: adoptar los valores medidos (−0,154) o
  declarar con ADR que la fuente retirada se mantiene. Lo que este ADR prohíbe es **dejarlo sin decidir**.
- **No obliga a que toda regla esté en verde.** Obliga a que su estado **se sepa y se escriba**.
- **No cuenta las 141 anteriores una por una.** El recuento de T51 corre **todos** los flags de regla y
  publica cuántos pasan; lo que no pase se lista con su nombre.

## Consecuencias

- **`docs/operations/reglas-que-gobiernan-v91.md`** con el recuento y la lista de las que no.
- **`check-rules.py --solo-reglas-gobiernan`** (paso 124): corre todos los flags y publica el recuento;
  falla si alguna regla nueva de la ronda no gobierna y no está declarada.
- **R136 sigue roja hasta T50.** Eso no es un fallo del gate: es el gate haciendo su trabajo por primera
  vez.

## Verificación

```bash
.venv/Scripts/python.exe scripts/check-rules.py --solo-reglas-gobiernan
.venv/Scripts/python.exe scripts/test-negative-control.py
```
