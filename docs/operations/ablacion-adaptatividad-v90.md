# La ablación que decide: ¿la adaptatividad o el tamaño del pool? (v90 · T44)

> **Artefacto de T44.** R106 exige que **solo la ablación valide composición**. Barajar el orden de
> las células o las tareas **no** valida una política: lo que la valida es revertirla y comprobar que
> el sistema empeora. Aquí se revierte, y el resultado no es el que el enunciado esperaba.

## 1 · Qué se revierte, exactamente

| | |
| --- | --- |
| se sustituye | `tamano_de_consulta(confianzas)` → un entero fijo |
| no cambia | el orden de consulta, el método de composición (`verificacion_cruzada`), el comparador, el banco |
| se mide | resueltas y tokens en las mismas 140 tareas |

Todo lo demás queda idéntico. Si el resultado cambia, cambia por la función; si no cambia, la función
no hacía nada.

## 2 · El resultado, contra los dos listones

| contra | resueltas | tokens | Δ resueltas | Δ tokens | Δ % |
| --- | ---: | ---: | ---: | ---: | ---: |
| `k = 3` fijo | 57 | 13 059 | **+7** | **−5 069** | **−38,8 %** |
| `k = 2` fijo | 63 | 8 615 | **+1** | **−625** | **−7,3 %** |
| adaptativa | **64** | **7 990** | — | — | — |

## 3 · Por qué el listón de R140 no decide nada

R140 pide que «el tamaño lo decida una función, no una constante», y nombra `CONSULTADAS = 3` como la
constante contra la que comparar. Ese listón **no distingue la función de una constante mejor
elegida**: `k = 2` fijo bate a `k = 3` fijo por +6 resueltas y −4 444 tokens sin ninguna función.

La razón está en la tabla del pool (T39): la curva tiene su máximo en dos células y **baja** a partir
de ahí. Contra un listón que ya está en el lado malo de la curva, cualquier cosa gana.

**El listón que sí decide es `k = 2` fijo**, porque es el techo de la propia función: con él, la
única diferencia posible entre las dos políticas es *cuándo* se consulta la segunda.

## 4 · El veredicto, en las dos direcciones

| dirección | medido | ¿se afirma? |
| --- | --- | --- |
| resueltas | **+1** tarea sobre 140 | **no**: es exactamente la resolución declarada (1 tarea) |
| tokens | **−625** tokens = **−7,3 %** | **sí**: la resolución es 1 token |

**Veredicto: `efecto real en coste, no afirmable en resueltas`.**

No es `artefacto` —revertir a `k = 2` fijo cuesta un 7,3 % más de tokens, que es un efecto medido y
en la dirección buena—. No es `efecto real` a secas —la calidad no sube de forma afirmable—. Y no es
`fragil`, porque las dos direcciones **no se contradicen**: apuntan a lo mismo, que la función compra
factura y no aciertos.

## 5 · Lo que la ablación deja claro y el enunciado no separaba

| peldaño | Δ resueltas | Δ tokens |
| --- | ---: | ---: |
| pool de 6 → pool de 2 | +10 | −25 239 |
| pool de 2 → función | +1 | −625 |

**El 91 % de las resueltas ganadas y el 97,6 % de los tokens ahorrados son del tamaño del pool.** La
adaptatividad aporta el 9 % y el 2,4 %. Atribuir el conjunto a la función sería el error que esta
ronda documenta tres veces: un número que sube por una causa y se cobra por otra.

## 6 · El control negativo que se hizo, y el que no

**Se hizo**: revertir a `k = 2` fijo y `k = 3` fijo, que es la ablación de R106.

**No se hizo**: barajar el orden de las células. No hace falta y además no valdría: R106 dice
expresamente que barajar el orden **no** valida composición. Se deja escrito para que nadie lo
presente más tarde como si lo fuera.

## 7 · La consecuencia sobre la cifra de la ronda

**Ninguna.** `tokens_por_tarea` lee `policies-ab-v39.json` → los tokens **entregados** por la política
activa, no los consumidos por el pool (`docs/operations/unidad-de-tokens-v90.md`, §4). El ahorro de
7,3 % de esta tabla es de **cómputo**, y este ítem no lo lee. Que un ítem no lo lea no es un defecto
del ítem: es el reparto de magnitudes que la ronda 90 dejó escrito.

Se dice aquí porque el §4 del prompt suponía que «bate a `k = 3` en resueltas con ≤ tokens» movería
la cifra. **Se cumple y no la mueve**: son dos preguntas distintas.

## 8 · Reproducirlo

```bash
.venv/Scripts/python.exe scripts/measure-consulta-adaptativa-v90.py
```

La ablación completa queda en `examples/consulta-adaptativa-v90.json` → `ablacion`.
