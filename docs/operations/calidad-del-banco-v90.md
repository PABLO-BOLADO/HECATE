# `calidad_del_banco` con el pool de 2: no lo mueve, y por qué (v90 · T55)

> **Artefacto de T55.** La fase 2 re-midió `calidad_del_banco` con el juez vigente y dio **0,5265**.
> La fase 5 tiene que decir si el pool de 2 la mueve. **No la mueve**, y este documento explica por
> qué en lugar de dejarlo en una línea.

## 1 · Qué mide el ítem

`calidad_del_banco` lee `examples/calidad-v90.json` (fase 2) y vale **0,5265** con `puntuar_tanda`
sobre **840 respuestas** de las **6 células**.

**Es una nota del banco, no de una composición.** Puntúa cada respuesta individual de cada célula
contra su referencia y promedia. No hay ninguna decisión de «cuántas células consultar» dentro del
ítem: las 840 respuestas se puntúan todas, se consulten o no.

## 2 · Por qué el tamaño de la consulta no puede moverlo

| | |
| --- | --- |
| qué entra en el cálculo | las 840 filas de `emergence-raw-v2.json` |
| qué **no** entra | ninguna política de consulta |
| depende de `k` | **no** |

Cambiar `k` cambia **qué respuestas se eligen** para entregar, no **qué respuestas existen**. El ítem
mide el segundo. Por eso su valor es **exactamente el mismo** con `k = 1`, `k = 2` o `k = 6`.

## 3 · Lo que sí lo movería, y no se hace

Lo que movería `calidad_del_banco` es **cambiar el corpus de respuestas**, es decir, volver a generar
las 840 con otro prompt o otra temperatura. Eso es una medición nueva y no está en el presupuesto de
la ronda: la fase 3 ya gastó las **430** generaciones declaradas y el §10 del prompt prohíbe rellenar
un hueco con un número.

## 4 · El ítem vecino que sí cambia, y hay que no confundirlos

Hay dos ítems que se parecen y no son lo mismo:

| ítem | qué mide | peso | ¿lo mueve el pool? |
| --- | --- | ---: | --- |
| `calidad_del_banco` | la nota del **banco** de respuestas | 0,04 | **no** |
| `cobertura_coste` | resueltas por 1000 tokens de la **composición** | 0,04 | **sí** |

El primero dice «qué buenas son las respuestas que existen». El segundo dice «cuántas resuelve el
tejido por lo que cuesta». Sólo el segundo incorpora una política de consulta, y por eso sólo el
segundo se mueve en esta fase.

## 5 · Lo que la fase 2 dejó abierto, y sigue abierto

`calidad_del_banco` **bajó** de 0,5645 a 0,5265 al cambiar el juez. Eso está publicado y con su causa:
el juez de tres componentes con calibración por tanda mide **más bajo** que el juez de embeddings, y
la bajada es del instrumento, no del sistema (`delta_del_instrumento` −0,038,
`delta_del_sistema` 0,0 en `examples/calidad-v90.json`).

**Nada de eso cambia aquí.** Se cita para que quien lea la cifra sepa que su valor actual no es
comparable con el de la ronda 88.

## 6 · Lo que este documento no afirma

- **No afirma** que el pool de 2 no mejore la calidad **entregada**. Mejorarla o empeorarla no es lo
  que este ítem mide; la calidad entregada la cobran `cobertura_coste` y `tokens_por_tarea`.
- **No re-mide** el banco. Re-mide el instrumento; eso lo hizo la fase 2.
- **No afirma** que 0,5265 sea un valor bueno. Es el del banco actual con el juez vigente.

## 7 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-calidad-v90.py   # fase 2, 0 generaciones
```

Declarado como **invariante a la fase**: si alguien cambia `k` y `calidad_del_banco` se mueve, hay un
defecto en el ítem, no una mejora.
