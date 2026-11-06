# ADR 0104 · R75 · Fragilidad o artefacto: tres resultados, tres caminos

- **Estado:** aceptado, **vinculante**
- **Fecha:** 2026-11-06
- **Cumple:** R75 · sustituye a R59 en la parte de veredicto

## 1 · La decisión: no hay cuarto escenario

Con **dos bancos ciegos** de tamaño adecuado (R73) y construcción ciega (R72), el resultado es uno de
tres, y solo tres:

| escenario | veredicto | qué se publica | qué se hace |
| --- | --- | --- | --- |
| `p < 0,05` en **los dos** y el control barajado **no alcanza** el valor real en ninguno | **efecto real** | paper publicable | **`v4.3.0`** y la afirmación fuerte entra en `vision.md` |
| `p < 0,05` en **uno** y no en el otro | **frágil** | las dos cifras, la palabra «frágil» en el título y en el abstract, y la causa probable | **`v4.2.1`** con el diagnóstico |
| `p ≥ 0,05` en **los dos** | **artefacto** | ADR de cierre de la línea actual, con el diagnóstico de qué falló | **`v4.2.1`** y reconstrucción obligatoria con otro enfoque |

**Prohibido el cuarto escenario.** Nada de «frontera», «fiabilidad», «tendencia», «casi», «en el
límite» o «los datos apuntan». Un veredicto es una de tres palabras.

## 2 · Por qué el control negativo entra en el criterio

Un `p < 0,05` en los dos bancos con un control barajado que **también** alcanza el valor real no
significa nada: significaría que barajar las respuestas produce el mismo resultado, es decir que lo
que se mide es **la forma del banco**, no la composición.

Ese es exactamente el caso del banco de validación de la ronda 77: real **1**, control máximo **1**.
Y del de la ronda 78 con P2: real **0**, control **0**. **Un empate con el azar no es un efecto
pequeño: es la ausencia de señal.**

## 3 · Lo que «artefacto» significa, y lo que no

**Significa:** con la construcción actual del banco, el efecto no aparece. **No significa** que la
composición de células heterogéneas sea inútil, ni que el proyecto esté acabado.

**Significa que la línea de medición actual —el banco compuesto de dos pasos con el juez de
embeddings y el umbral 0,60— no demuestra emergencia.** Se cierra **esa línea**, con ADR y con el
diagnóstico de qué falló, y la Fase 6 de esta ronda decide si la siguiente se abre con otro enfoque.

**Lo que hay que diagnosticar antes de cerrar, y son cuatro cosas:**

1. **¿El umbral?** El baseline de la ronda midió que el efecto vive en una ventana de 0,05: a 0,575 el
   `p` es 0,363 y a 0,55 la célula sola gana 43 a 34.
2. **¿La concentración?** Las 18 ganadoras de los dos bancos ampliados usan todas la tarea de origen
   número 3.
3. **¿El juez?** Un juez de embeddings que puntúa 0,61 frente a 0,59 no está midiendo una diferencia
   de capacidad; está midiendo ruido con dos decimales.
4. **¿El pool?** Con un solo especialista, la mitad de la pregunta —la especialización— no se ha
   medido nunca.

**Un artefacto diagnosticado es un resultado científico.** Publicar «esto no se sostiene, y aquí está
por qué» es más valioso que publicar un efecto que nadie consigue replicar.

## 4 · Por qué este ADR prohíbe reabrir sin reconstruir

Si el veredicto es `artefacto`, **la siguiente medición exige un enfoque distinto**, no un banco más
grande con el mismo generador. Cuatro rondas de «faltan tareas» ya han demostrado que **más tareas del
mismo tipo no cambian el resultado**: lo que cambia es la tarea, no el tamaño.

## 5 · La regla de las tres palabras, aplicada a lo ya publicado

| ronda | lo que se publicó | ¿era una de las tres palabras? |
| --- | --- | --- |
| 76 | «efecto» con 6 de 40 | sí |
| 77 | «efecto» y «no se reproduce en validación» | **no**: dos veredictos a la vez |
| 78 | «frágil» implícito en el título, sin la palabra en el artefacto | **casi**: se corrigió en el informe |

**Desde esta ronda, el artefacto `veredicto-v79.md` declara una de las tres palabras en su primera
línea, y el `check` la busca ahí.**

## Verificación

`python scripts/check-rules.py --solo-veredicto`, **paso 62** de `verify.sh`: exige que
`docs/benchmarks/veredicto-v79.md` contenga exactamente una de `efecto real`, `fragil` o `artefacto`
como veredicto declarado, con las dos cifras de los dos bancos y los dos `p`, y que la acción
correspondiente esté en el ADR de release.
