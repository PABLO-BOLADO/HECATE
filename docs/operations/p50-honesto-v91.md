# El p50 honesto y su descomposición (v91 · T14)

**Este documento escribe la aritmética, no la estima.** Las cifras salen de `examples/latencia-v91.json`,
y la descomposición la calcula el propio medidor (`_descomposicion_del_p50`), no una hoja de cálculo al
margen.

## 1 · La fórmula, y por qué se escribe así

$$p50 \approx \text{tokens} \times ms\_por\_token + \text{término fijo}$$

Los dos primeros términos son el **trabajo**: cada token cuesta un tiempo de decodificación. El tercero
es lo que se paga una vez por petición y no depende del tamaño de la respuesta: el *prefill* del
prompt, el arranque de la petición y la latencia del primer token.

**El término fijo no se escribe a mano: se mide como residuo.**

$$\text{término fijo} = p50_{medido} - \text{tokens} \times ms\_por\_token$$

Es la única forma honesta de publicarlo: si se fijara antes, sería una constante elegida para que la
cuenta cuadre, que es el defecto que esta ronda corrige en la fórmula del prompt.

## 2 · La aritmética, con las cifras de la medición

| concepto | fórmula | valor |
| --- | --- | ---: |
| tokens por tarea | medidos, brazo A | **62,12** |
| coste por token | `p50 / tokens` | **171,55 ms** |
| producto | `62,12 × 171,55` | **10 656,7 ms** |
| p50 medido | mediana de 5 pasadas | **10 657,3 ms** |
| **término fijo** | `p50 − producto` | **0,6 ms** |

**El término fijo es prácticamente cero.** No porque no exista overhead —existe y está medido en 35,94
ms (`examples/api-latency.json`)—, sino porque `ms_por_token` se define como `p50 / tokens`: **absorbe
el término fijo por construcción**. La descomposición no separa lo que la definición junta.

> **Conclusión 1.** La fórmula `p50 = tokens × ms_por_token + fijo` es **una identidad vacía** cuando
> `ms_por_token` se define como cociente. Sirve para **predecir un p50 a partir de unos tokens** usando
> la tasa de otra medición, pero **no** sirve para descomponer una medición consigo misma.

## 3 · Por qué esto importa: el término de 330 ms del prompt

El §0.1 del prompt 91 usa `p50 = tokens × 105,94 + 330` y cita como fuente «`docs/operation de la
ronda 90`», **un fichero que no existe**. El baseline de la ronda (T1, §3.3) ya comprobó que:

- con esa fórmula, **91,72 tokens predicen 10 046,8 ms**, y el artefacto mide **9 717,2 ms**;
- el error es **+329,6 ms (+3,39 %)** — exactamente el término que se añadió;
- el *overhead* medido de HECATE es **35,94 ms**, no 330.

Ahora, con la medición del producto, la misma fórmula **falla por más**:

| tokens | la fórmula del prompt | lo medido |
| ---: | ---: | ---: |
| 91,72 | 10 046,8 ms | **9 717,2 ms** (ronda 90) |
| 62,12 | 6 911,4 ms | **10 657,3 ms** (el producto) |

**Se equivoca por 3 745,9 ms en el segundo punto, y en la dirección contraria.** El motivo: la tasa de
105,94 ms/token se midió **con 91,72 tokens**, y a ese tamaño la tasa —que es un cociente— es **casi la
mitad** de la que se obtiene a 62 tokens (171,55). Un cociente no se extrapola.

> **Conclusión 2. Las proyecciones del §0.1 del prompt no se adoptan**, y ahora hay una segunda razón
> además de la del baseline: la tasa que usan **no es constante**, y el error crece al alejarse del punto
> donde se midió.

## 4 · Lo que sí es una magnitud: el coste marginal entre dos brazos

$$\text{coste marginal} = \frac{p50_B - p50_A}{\text{tokens}_B - \text{tokens}_A}$$

Con los brazos A y C, los dos con `max_tokens = 64` y distinta política de entrega:

$$\frac{10\,657{,}3 - 1\,487{,}9}{62{,}12 - 21{,}98} = \frac{9\,169{,}4}{40{,}14} = \mathbf{228{,}4\ ms/token}$$

**Ese número no depende de ninguna definición circular**: es lo que cuesta, medido, cada token de más.

$$\text{p50 con } 21{,}98 \text{ tokens} = 10\,657{,}3 - (62{,}12 - 21{,}98) \times 228{,}4 = \mathbf{1\,487{,}9\ ms}$$

que es, por construcción, el p50 medido del brazo C. La cuenta cierra a ±0 % porque se calcula con los
dos extremos: **no es una predicción, es una comprobación de que la recta pasa por los dos puntos.**

Lo que sí predice es **un tercer punto que no está en la recta**: el brazo D (`max_tokens = 96` con
instrucción).

| brazo | tokens | p50 que predice la recta | p50 medido | error |
| --- | ---: | ---: | ---: | ---: |
| **D · volcado** | 23,73 | 10 657,3 − 38,39 × 228,4 = **1 887,7 ms** | **1 595,5 ms** | **+292,2 ms (+18,3 %)** |

**El modelo lineal falla en el tercer punto por un 18,3 %.** La recta pasa por los dos puntos con los
que se construye y **no** sirve para extrapolar fuera de ellos. Se publica.

> **Conclusión 3.** El coste marginal de 228,4 ms/token es correcto **entre los dos brazos que lo
> definen** y **no** es un modelo del sistema. El error del 18,3 % en el tercer punto dice que la
> relación no es lineal: a más tokens, el coste por token baja, que es exactamente lo que muestra la
> tasa de la ronda 90 (105,94 ms/token con 91,72 tokens).

## 5 · El techo de lo que este documento puede afirmar

La medición tiene una **Δ mínima detectable de 4 716,5 ms** (rango 44,26 %), declarada en el artefacto
(R126). Eso significa que:

| afirmación | diferencia | ¿supera la resolución? |
| --- | ---: | --- |
| la instrucción baja la latencia (10 657 → 1 488) | 9 169,4 ms | **sí** |
| el tope baja la latencia (10 657 → 6 276) | 4 381,5 ms | **no: `no medible`** |
| el p50 del producto difiere del de la ronda 90 | 940,1 ms | **no: `no medible`** |

**La tercera fila es la que importa para P3, y por eso P3 no se decidió con latencia.** Se decidió con
el **estado del ítem**, que es una función monótona del p50: 0,1342 frente a un umbral de 0,30. La
resolución del instrumento no cambia que 0,1342 < 0,30, ni siquiera en la pasada más favorable (0,2375).

## 6 · Lo que este documento NO hace

- **No adopta la instrucción de brevedad.** Fase 3, con la ablación de R106 y la nota delante (R143).
- **No declara bueno el modelo lineal.** Se comprueba con un tercer punto y falla por 18,3 %; se escribe.
- **No re-mide la falsación de P3** (R14).
- **No usa la fórmula del prompt.** Se publica solo para mostrar cuánto se equivoca.

## 7 · Verificación

```bash
.venv/Scripts/python.exe scripts/analiza-latencia-v91.py
```

La salida trae el contraste de P3 con su criterio, la tabla de los cuatro brazos y el delta de los dos
ítems **leídos del árbol**. La descomposición del artefacto la escribe el medidor: si este documento y
`examples/latencia-v91.json` no coinciden, el documento está mal.
