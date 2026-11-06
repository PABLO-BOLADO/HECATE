# ADR 0091 · El objetivo v3: el intersticio medido, no la metáfora

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R68

## 1 · El problema

El objetivo del producto se ha reescrito tres veces y cada reescritura ha movido lo que cuenta
como éxito:

| versión | objetivo | qué lo falsó |
| --- | --- | --- |
| v1 | «más rápido que un solo nodo» | la latencia no tenía instrumento con resolución (ADR 0083) |
| v2 | «no pierde inteligencia al escalar» | `I(3) − I(2) = 0,0034`, indistinguible de cero (ADR 0067) |
| **v3** | **«resuelve lo que ninguna célula puede»** | **el efecto no se reproduce: 7/61 contra 1/49** |

La v2 midió una **ausencia** de pérdida. Una ausencia no es un producto. La v3 mide una
**presencia**: tareas en las que el tejido acierta y la mejor célula sola falla. Es la única
formulación de las tres que se puede falsar con un solo número y que, si sale positiva, es una
capacidad y no una no-regresión.

## 2 · La decisión

**El objetivo de HECATE v4.2.0 es `T = n_tejido / total` sobre un banco compuesto: tareas cuyo
enunciado exige dos pasos de categorías distintas y en las que el tejido acierta y la mejor célula
sola falla en al menos uno.**

Tres condiciones, las tres obligatorias, para que `T` cuente:

1. **`p < 0,05`** en el banco ampliado (`binomial exacta`, una cola, H0: el tejido y la mejor célula
   empatan).
2. **`p < 0,05`** en un **banco independiente** construido con otras tareas del mismo pool y pares
   invertidos (ADR 0093).
3. **El control negativo barajado no alcanza el valor real.** Si barajar las respuestas produce el
   mismo número, lo que se está midiendo es la forma del banco, no la composición.

**Si falla la condición 2, `T` se pondera por la fracción de bancos que confirman** (R67). No se
elige el banco que conviene: se publican los dos y el que no reproduce **resta**.

## 3 · Por qué la condición 2 es la que importa

La ronda 77 encontró `7 de 61` con `p = 0,0078` en un banco que se había construido **buscando** el
efecto. Un banco construido buscando un efecto lo encuentra con más facilidad de la que luego tiene.
El banco independiente es la prueba de que no fue así, y la prueba **falló**: `1 de 49`, `p = 0,50`,
y el control barajado empató con el valor real.

Escribir esto en el ADR y no solo en el informe es deliberado: la condición 2 no es «un análisis más
que estaría bien tener», es **lo que separa un producto de una coincidencia**, y por eso vive en la
regla y no en el apéndice.

## 4 · Lo que este ADR NO decide

- **No decide cuánto vale `T`.** Eso lo mide cada ronda y se publica, salga lo que salga.
- **No decide qué es una célula.** Eso es el ADR 0096.
- **No sube el peso de `T` para que el número quede bien.** El peso es 0,04 y se declara en el
  ADR 0092 junto al sitio de donde se toma.

## Verificación

`python scripts/check-rules.py --solo-capacidad-compuesta` comprueba que `compute-capacity.py`
declara `tareas_compuestas_resueltas` con peso **≥ 0,04**, que su fuente nombra un fichero del banco
compuesto y que la suma de `PESOS` sigue siendo **1,00**.
