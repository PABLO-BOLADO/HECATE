# Diagnóstico del instrumento · los tres defectos de la ronda 87

> Los tres se **verificaron antes** de escribir una línea de código, con el comando que los verifica.
> El baseline está en [`prompt87-baseline.md`](prompt87-baseline.md).

## Resumen

| # | defecto | comando | antes | después |
| --- | --- | --- | --- | --- |
| **D1** | la fórmula no lee el control negativo del eje | `grep -c entra_en_la_formula scripts/compute-capacity.py` | **0** | **5** |
| **D2** | el documento canónico deriva del cálculo | `grep -oE 'CAPACIDAD: [0-9.]+' docs/operations/real-progress.md` | **70.38** (real 70,47) | **69.34** (real 69,34) |
| **D3** | el ADR 0141 declaró una condición falsa | `ls scripts/measure-banco-creatividad-v86.py` | **no existe** | existe con otro nombre |

---

## D1 · un eje aportaba con su control en contra

### El síntoma

La cifra publicada de la ronda 86 era **70,47** e incluía **1,125 puntos** del eje de `coherencia`. Ese
eje mide **0,375**, y su propio control negativo —barajar `requires`, que es el test de R72— sale
`efecto real (negativo)`: **la señal es peor que el azar (0,5208)**. Es decir, el tejido acierta
*menos* cuando el pool dice que sí que cuando dice cualquier cosa.

Un eje así no puede sumar. Y sumaba.

### La causa

`scripts/compute-capacity.py`, antes de esta ronda:

```python
def medida_de_manifestacion() -> dict[str, tuple[float, str]]:
    ...
    resultado[clave] = (acotar(float(datos[campo])), fuente)  # ← solo `estado`
```

`build-ejes-v82.py:100` llevaba **desde la ronda 82** escribiendo el campo que lo decide:

```python
"entra_en_la_formula": desenlace in {"efecto real", "fragil"},
```

El campo se publicaba, se citaba en los documentos y **no cambiaba la aritmética**. Era documentación.

### La aritmética, descompuesta

| eje | estado | peso | aporte antes | aporte después |
| --- | ---: | ---: | ---: | ---: |
| `capacidad_solo_tejido` | 0,444444 | 0,06 | 2,6667 | 2,6667 |
| `cobertura_coste` | 0,441031 | 0,04 | 1,7641 | 1,7641 |
| **`coherencia`** | 0,375000 | 0,03 | **1,1250** | **0,0000** |
| `versatilidad` | 0,000000 | 0,02 | 0,0000 | 0,0000 |
| | | | **5,5558** | **4,4308** |

**Δ = −1,1250 puntos.** Capacidad **70,47 → 69,345**, que el script imprime como `69.34`.

### Por qué no se reparte el peso

Si coherencia pesa 0,03 y se reparte entre los otros tres, los tres suben **porque hay un eje menos**.
El sistema no ha mejorado: ha dejado de restar. Es el error de la ronda 82 con otro nombre, y una
métrica que sube al retirarle un sumando no es una métrica. El hueco se queda hueco.

### La puerta de vuelta

El control negativo es el que manda, no el estado. Si mañana el control de coherencia sale
`efecto real`, `build-ejes-v82.py` escribe `true` y **el eje vuelve a sumar solo**. La diferencia
entre retirar un eje y enterrarlo.

---

## D2 · el gate de capacidad tenía una tolerancia diez veces mayor que la deriva

### El síntoma

| fuente | valor |
| --- | ---: |
| `compute-capacity.py --quiet` (antes de D1) | **70,47** |
| `grep -oE 'CAPACIDAD: …' docs/operations/real-progress.md` | **70.38** |
| deriva | **0,09** |
| tolerancia del paso 26 de `verify.sh` | **1,00** |

El paso existía para que «el documento coincida con el cálculo» y admitía una diferencia **once veces
mayor** que la que tenía delante.

### La causa, que además explica su origen

El ADR 0140 y el ADR 0143 dicen los dos la misma frase: *«Capacidad 70,38 → 70,47»*. La ronda 86
**subió la cifra 0,09** al recablear `eje-cobertura-v86.json` (0,421 → 0,441) y **no actualizó**
`real-progress.md`. El gate pasó porque la tolerancia lo permitía.

No es un descuido de una línea: es un gate que no podía fallar por lo que tenía que vigilar.

### La reparación

1. **Tolerancia 1,00 → 0,05** en `verify.sh` (paso 26) y en `test_capacity.py` (`TOLERANCIA`). 0,05 es
   media centésima por encima del redondeo a dos decimales del script: no admite ninguna cifra
   distinta.
2. **Control negativo del propio paso**: se comprueba que una deriva de 0,50 **sí** dispara el `die`.
   Sin esto, una comparación mal escrita (comparar el documento consigo mismo, por ejemplo) pasaría
   siempre y el paso sería decorativo.
3. **La cifra del documento se pone a 69,34**, que es lo que da el cálculo después de D1.

---

## D3 · una condición escrita por lo que la propuesta iba a producir

### El síntoma

```bash
grep -n "condición" docs/adr/0141-creativity-bank.md
# «el script existe y el banco está sellado — las dos cosas ciertas hoy»
```

```bash
ls scripts/measure-banco-creatividad-v86.py
# No such file or directory
```

Una de las dos era falsa.

### Por qué importa más de lo que parece

El ADR 0141 se escribió para arreglar un cero que **no se sabía de quién era** (del tejido o del
banco). Al declarar cumplida una condición que no lo estaba, el ADR reprodujo el defecto que venía a
corregir: publicó un estado por la intención, no por el árbol.

### La reparación

- Se escribe `scripts/measure-banco-creatividad.py` (**no** `…-v86.py`: el prefijo `v86` en un script
  de la ronda 87 sería una fecha falsa en un nombre de fichero).
- El gate gana el paso 95: el artefacto dice `medido: true` con número **o** dice `medido: false` y el
  documento lo repite con esas palabras.
- Se corrige con **errata** ([ADR 0150](../adr/0150-errata-0141.md)), no reescribiendo el ADR fechado.

---

## Lo que los tres tienen en común

Los tres son **un control que existe y no gobierna**:

| defecto | el control | qué le pasaba |
| --- | --- | --- |
| D1 | `entra_en_la_formula` en el artefacto | se escribía y no se leía |
| D2 | paso 26 de `verify.sh` | se ejecutaba con una tolerancia que lo anulaba |
| D3 | campo `condición` del ADR 0141 | se afirmaba sin comando |

Es la misma lección de la ronda 62 —*el listón está en el código, no en los documentos*— aplicada al
instrumento en vez de al producto. **Un control que no puede fallar no es un control; es un adorno con
nombre de control.** Y los tres fallaban en la misma dirección: dejaban la cifra **alta**.

Por eso el primer acto de la ronda 87 es **bajar la cifra** de 70,47 a 69,34. Una métrica que nunca ha
bajado por un defecto propio no ha demostrado que pueda bajar por un defecto propio.
