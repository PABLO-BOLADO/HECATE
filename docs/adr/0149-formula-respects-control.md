# ADR 0149 · Un eje sume solo si su propio control negativo lo permite

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 87
- **Reglas**: R121, R11, R75, R82

## Contexto

Este es el defecto **D1** de la ronda. La fórmula de capacidad suma los cuatro ejes así:

```python
def medida_de_manifestacion(artefacto):
    return float(artefacto["estado"])  # ← solo lee `estado`
```

Y el artefacto de cada eje trae, escrito por `build-ejes-v82.py:100`, un campo que dice si ese eje
puede sumar:

```python
"entra_en_la_formula": desenlace in {"efecto real", "fragil"},
```

**La fórmula no lo lee.** El campo existe, se publica, se audita a mano en los documentos… y no
cambia la aritmética. Es documentación, no un control.

La consecuencia concreta: el eje de coherencia tiene `estado: 0.375` y
`desenlace: "efecto real (negativo)"` — su señal es **peor que el azar** (0,5208). Su control dice
que no puede sumar. Y aporta **1,125 puntos** igual. Un eje que ha demostrado que no mide nada sigue
pagando.

## Opciones consideradas

| opción | motivo del descarte |
| --- | --- |
| **A** · corregir a mano la cifra en el documento | el cálculo vuelve a 70,47 en la siguiente ejecución |
| **B** · retirar el eje y **repartir su peso** entre los otros tres | sube la cifra por haber quitado un eje: es el error de la ronda 82 con otro nombre |
| **C** · leer el flag y devolver **0** cuando es `false`, sin repartir | **elegida** |
| **D** · retirar el eje y declarar `capacidad` no computable | la fórmula funciona: lo que falla es un sumando |

La opción **B** es la trampa. Si coherencia pesa 0,03 y se reparte entre los otros tres, los tres
suben *porque* hay un eje menos. El sistema no ha mejorado: ha dejado de restar. **El peso retirado no
se redistribuye**: se pierde, y la cifra baja. Una métrica que sube al retirarle un sumando no es una
métrica.

## La decisión

```python
RETIRADOS = {"artefacto", "efecto real (negativo)", "sin control"}


def medida_de_manifestacion(artefacto):
    if artefacto.get("entra_en_la_formula") is False:
        return 0.0, fuente_retirada_por_control(artefacto)
    if "entra_en_la_formula" not in artefacto:
        return float(artefacto["estado"]), fuente_sin_flag(artefacto)
    return float(artefacto["estado"]), fuente_normal(artefacto)
```

Cuatro detalles que se aceptan y se escriben:

1. **Un flag ausente cuenta como `true` y lo dice.** Un artefacto viejo no se puede romper, pero
   tampoco se puede callar: la fuente del ítem lo declara en el informe.
2. **El ítem sigue existiendo con valor 0**, no desaparece de la lista. Un eje retirado que
   desaparece deja de verse; un eje retirado con 0 y su motivo al lado se audita.
3. **`fragil` cuenta.** Es lo que dice `build-ejes-v82.py` y es coherente con el ADR 0122: un efecto
   débil en la dirección correcta es información. La prosa de R121 lo lista entre los retirables y
   ahí hay una discrepancia que este ADR **no** resuelve cambiando la política: se resuelve leyendo el
   flag, que es la fuente única. Hoy no cambia la aritmética (`versatilidad` = 0). Queda escrito para
   que nadie lo descubra cuando valga algo.
4. **El control negativo es el que manda**, no el estado. Si mañana el control de coherencia sale
   `efecto real`, el flag cambia a `true` y el eje vuelve a sumar **solo**. La puerta de vuelta está
   abierta y es automática: es la diferencia entre retirar un eje y enterrarlo.

## Consecuencias

| concepto | antes | después | Δ |
| --- | ---: | ---: | ---: |
| aporte de capacidad | 2,6667 | 2,6667 | 0 |
| aporte de cobertura | 1,7641 | 1,7641 | 0 |
| aporte de coherencia | **1,1250** | **0,0000** | **−1,1250** |
| aporte de versatilidad | 0,0000 | 0,0000 | 0 |
| **CAPACIDAD** | **70,47** | **69,345** | **−1,125** |

- La cifra **baja** y se publica. Es la prueba de que la métrica puede fallar; sin ella, todo lo que
  sube es sospechoso.
- `69,345` es la nueva base de R38. El umbral sigue en **+2,00**: no se ablanda porque la base baje.
- El paso 26 de `verify.sh` pasa de tolerancia **1,0** a **0,05** y lleva un **control negativo** que
  comprueba que el gate falla cuando el documento dice 70,47 y el cálculo 69,345.

## La condición que se cumple con el comando

```bash
grep -c 'entra_en_la_formula' scripts/compute-capacity.py    # antes 0, después ≥2
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet # antes 70.47, después 69.345
```

Las dos juntas. La primera sola se satisface con un comentario; la segunda sola se satisface
restando a mano. La prueba de que el flag **gobierna** es el tercer test de T13: un artefacto con
`entra_en_la_formula: false` y `estado: 1.0` **no suma**, y uno con `true` y `estado: 1.0` **sí**.
