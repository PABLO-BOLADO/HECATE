# ADR 0142 · La ganancia se mide en total y por categoría ganada

- **Estado**: aceptado
- **Fecha**: 2026-11-09
- **Ronda**: 86
- **Reglas**: R115

## Contexto

`v4.3.3` publicó la ganancia **total** de la síntesis: 64 frente a 58, **+6**. Ese número mezcla las
dos categorías que ganan con las cinco que dan cero. Un lector no puede saber, con esa cifra sola, si
el progreso es uniforme o si está concentrado.

Peor: una síntesis que gana 6 en unas categorías y pierde 6 en otras daría el mismo total. **El total
solo no distingue una ganancia de un intercambio.**

## La decisión

Se publican **dos** cifras, siempre juntas:

| métrica | definición |
| --- | --- |
| ganancia **total** | `síntesis` − `ablación` sobre todas las categorías |
| ganancia **por categoría ganada** | suma de los Δ **positivos**, y recuento de categorías con Δ > 0 |

Y un criterio de cumplimiento: **≥+6 en al menos 3 categorías**.

## El resultado de esta ronda

| métrica | valor |
| --- | ---: |
| ganancia total | **+5** (63 vs 58) |
| ganancia por categoría ganada | **+5** |
| categorías con Δ > 0 | **2** (`depuracion` +3, `codigo` +2) |
| categorías con Δ ≥ +6 | **0** |
| criterio de R115 | **no cumple** |

**Las dos cifras coinciden**, y eso es una buena señal: no hay categorías donde la síntesis pierda en
neto mientras otras la rescatan. Las cinco categorías que empatan lo hacen por **delegación
explícita** en `TIPOS_INDIVISIBLES`, no por casualidad.

## Por qué no se mueve el umbral

Si el criterio fuera «ganancia total > 0», esta ronda cumpliría. No se cambia. Un umbral que se
ajusta al resultado deja de vigilar nada — es la lección del ADR 0040 sobre los umbrales renegociados.

El criterio queda pendiente con su condición de reapertura: bancos cuyas referencias declaren los
pasos intermedios (ADR 0139).

## Lo que no se sabe

- Si 3 categorías es el número correcto. Se eligió antes de medir y se mantiene; si siempre resulta
  inalcanzable, será un umbral imposible y entonces se renegociará **con el ADR que R46 exige**, no
  por conveniencia.
- Si la delegación en `seleccion` de las cinco categorías es la decisión correcta a largo plazo, o
  sólo la correcta mientras no haya bancos componibles.
