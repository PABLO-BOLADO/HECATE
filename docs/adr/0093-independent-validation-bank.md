# ADR 0093 · El banco de validación se construye antes de mirar el resultado

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R68

## 1 · El hecho que obliga

El banco compuesto de la ronda 77 (`composite-bank-v77.json`, 61 tareas) se construyó para **buscar**
el efecto: tareas de dos pasos, categorías distintas, del mismo pool. Encontró `7 de 61`,
`p = 0,0078`.

El banco independiente (`composite-bank-v77-val.json`, 49 tareas) se construyó con **otras** tareas
del mismo pool y los pares **invertidos**. Encontró `1 de 49`, `p = 0,50`, y el control negativo
barajado **alcanzó el valor real**.

**La diferencia entre los dos bancos no es la dificultad: es el orden en que se construyeron respecto
al resultado.** Uno se construyó para encontrar; el otro para comprobar.

## 2 · La decisión

**Todo efecto que se publique como capacidad de HECATE tiene que medirse en dos bancos, y el banco
de validación tiene que ser independiente del principal por sus TAREAS DE ORIGEN, no por sus
etiquetas.** Cuatro reglas:

1. **Fijado antes de ver el resultado.** Se construye, se versiona y se commitea **antes** de
   ejecutar la medición sobre el principal.
2. **Sin tareas de origen compartidas.** Ni las tareas de una sola célula que se componen ni sus dos
   pasos. Medido en la ronda 78: el ampliado usa **39** tareas de origen y la validación **35**, y
   **no comparten ninguna**.
3. **Con los pares invertidos** respecto al principal: si el principal compone `(a, b)`, el de
   validación compone `(b, a)`.
4. **Con control negativo barajado** y el mismo tamaño de muestra, para saber qué produce el azar.

**La independencia se comprueba por `tarea_de_origen`, no por `id`.** Los dos bancos **etiquetan**
sus tareas `X-001`, `X-002`… por posición, así que **33 etiquetas `id` colisionan** entre ellos sin
que el contenido se repita. Una comprobación que mirase el `id` acusaría de dependencia a dos bancos
que no comparten ni una tarea: un falso positivo de manual, y el tipo de defecto que la ronda 77 ya
sufrió con `_plano()` y las tablas de markdown.

**Criterio de publicación:** `p < 0,05` en **los dos** bancos. Si confirma en uno y no en el otro, el
efecto **no se publica como capacidad**; se publica como **hallazgo frágil**, con las dos cifras y la
palabra «frágil» en el título del documento.

## 2.1 · La ronda 78 no construye un banco nuevo, y es a propósito

La ronda 78 **cambia la regla de puntuación, no los datos**. Mide las cuatro formulaciones de
composición (ADR 0094) sobre los **dos bancos ya fijados en la ronda 77**.

Eso es una protección **más fuerte** que construir un banco nuevo, no más débil: un banco fijado en
la ronda 77 **no se puede afinar contra el resultado de la ronda 78**. Quien quisiera hacer trampa
tendría que haber modificado el banco antes de saber qué regla se le iba a aplicar.

Lo que sí se construye es un **tercer banco de formato homogéneo** (F4), con su criterio declarado
antes de medir, para atacar la hipótesis de que la concatenación falla por mezclar registros.

## 3 · Por qué no vale «ajustar el banco de validación»

Porque el banco de validación existe **para poder decir no**. Un banco de validación que se retoca
hasta que confirma es el banco principal con otro nombre. La ronda 77 lo dejó escrito y la ronda 78
lo convierte en regla: el banco de la ronda 77 queda **congelado** y cualquier banco nuevo se
commitea **antes** de que exista la medición que lo usa.

## 4 · Qué se hace con el resultado de la ronda 77

No se borra y no se reescribe. `7 de 61` y `1 de 49` se publican **juntos**, con `p = 0,0078` y
`p = 0,50` en la misma tabla, en el informe, en el paper y en la portada. La ronda 78 no repite el
banco principal de la 77 para ver si «ahora sale»: **repetir hasta que salga es lo contrario de
medir.**

## Verificación

`python scripts/check-rules.py --solo-validacion-independiente`, paso 55 de `verify.sh`: exige que
existan los dos bancos, que **no compartan ninguna `tarea_de_origen`** y que el informe publique
**las dos** cifras con **los dos** `p` y la palabra «frágil».
