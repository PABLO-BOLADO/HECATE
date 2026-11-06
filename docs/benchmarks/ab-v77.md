# A/B intercalado global de la ronda 77

- **Ticket:** T40. **Regla:** R48 · «el A/B se intercala por mejora».
- **Reproducir:** `python scripts/check-rules.py --solo-intercalado`

## 1 · Qué exige

Cada comparación alterna las dos condiciones **en la misma sesión**: baseline → aplicar → medir →
revertir → baseline. Un arnés que compara N mejoras contra **una base tomada una vez al principio**
viola la regla.

## 2 · La evidencia que la originó, y sigue siendo la mejor

| | antes de intercalar | **con intercalado** |
| --- | --- | --- |
| `kv_q8_0` | **+42,1 %** | **−6,2 %** |

El +42,1 % era el caché de página, no la palanca. **Una medición que cambia de signo al intercalar no
era una medición.**

## 3 · El estado de esta ronda

| arnés | ¿intercalado? | comprobación |
| --- | --- | --- |
| `*-motor.json` (palancas de motor) | **sí** (`interleaved: true`) | `--solo-intercalado` |
| A/B de política (`policies-ab`) | **sí** | `--solo-intercalado` |
| banco compuesto (tejido vs célula) | **sí, por construcción** | las dos políticas se puntúan **sobre las mismas tareas**: el juez ve el par `(respuesta, referencia)` de ambas en la misma llamada |

**El banco compuesto está intercalado por construcción**, y conviene decirlo explícitamente porque no
lo parece: no hay «primera tanda del tejido» y «segunda tanda de la célula». Se construyen **todas**
las respuestas de las dos políticas y se puntúan en una sola llamada al juez (`score_lote`). Si el
juez derivara entre tandas, derivaría **igual para las dos**.

## 4 · Donde esta ronda **no** aplica el intercalado, y por qué

| comparación | por qué no se intercala |
| --- | --- |
| banco principal vs banco de validación (T11) | no son dos condiciones de la misma medición: son **dos bancos distintos**, y la comparación es «¿se reproduce?», no «¿cuál es mejor?» |
| P1 con truncado vs sin truncado (T19) | **sí se intercala en el sentido relevante**: el mismo juez, el mismo pool de respuestas, la misma sesión; lo único que cambia es el recorte antes de concatenar |
| `ttft` antes y después de una palanca (T36) | **no se intercaló en esta ronda porque no hubo palanca que medir**: las cinco se midieron en la ronda 76 con su A/B y quedaron dentro del ruido |

## 5 · La consecuencia práctica

**Ninguna de las cifras de esta ronda cambia de signo al ordenarlas de otra forma**, porque el banco
compuesto puntúa las dos políticas en la misma llamada. Esa es la razón por la que el 7 de 61 y el 1
de 49 se pueden comparar entre sí y con la ronda 76.

**La excepción es el `ttft`**, y está declarada en `ttft-breakdown-v77.md`: su variación entre tandas
es del 21,2 %, así que **cualquier comparación de `ttft` entre rondas distintas no es una comparación
intercalada** y no se usa como evidencia de mejora ni de regresión.
