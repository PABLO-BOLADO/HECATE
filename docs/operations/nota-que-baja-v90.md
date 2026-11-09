# La nota de la política activa: de 0,5645 a 0,5265, y las dos columnas (T22, T26)

- **Ronda**: 90 · **Fase**: 2 · **Reglas**: R11, R123, R136, R138

## El artefacto, con lo que R138 exige

`examples/calidad-v90.json` declara los dos instrumentos y **tres** cifras que no se suman entre sí:

```json
"instrumento_anterior": "juez de 1 componente (all-MiniLM-L6-v2, coseno, corte 0,7)",
"instrumento_nuevo": "juez de 3 componentes (correccion 40, razonamiento 40, calibracion 20)",
"nota_con_instrumento_anterior": 0.5645,
"nota_con_instrumento_nuevo":    0.5265,
"delta_del_instrumento":        -0.0380,
"delta_del_sistema":             0.0,
"delta_del_sistema_motivo": "el sistema no cambia en la fase 2: solo el instrumento"
```

**`delta_del_sistema = 0,0`** y no es un hueco: es la respuesta correcta. En la fase 2 **no se ha
tocado el sistema**. El binario responde exactamente lo mismo que antes. Lo único que cambia es con qué
se mide lo que responde.

## Las dos columnas, juntas y sin comparar como si fueran la misma magnitud

| | valor | qué es |
| --- | ---: | --- |
| nota con el instrumento anterior | **0,5645** | lo que el ítem vale hoy, con el juez retirado |
| nota con el instrumento nuevo | **0,5265** | lo que vale con el vigente |
| **Δ del instrumento** | **−0,0380** | atribuido al cambio de juez, no al sistema |
| Δ del sistema | 0,0 | no hay cambio de sistema en esta fase |

Las dos cifras **no se comparan en el sentido de «cuál es la buena»**: la buena es la segunda, porque
la primera está medida con un instrumento que el proyecto declaró inservible para esto. Pero se publica
la primera porque **es la que la fórmula usaba**, y sin ella no se puede saber cuánto cambió.

## ¿Y si la nota baja? Baja, y se publica

El T26 pregunta explícitamente qué hacer si el juez vigente puntúa más bajo. La respuesta está escrita
desde antes:

| opción | veredicto |
| --- | --- |
| quedarse con 0,5645 porque es más alto | **prohibido**: es conservar una fuente retirada por conveniencia |
| publicar la bajada y bajar el ítem | **esto** |

```
puntos = 0,04 × (−0,0380) × 100 = −0,152
```

**La capacidad pierde 0,15 puntos.**

### Por qué esto es lo correcto y no una ronda fallida

La ronda se abrió con un hallazgo cierto —el 13 % del peso mide con un instrumento retirado— y una
promesa implícita: que arreglarlo subiría la cifra. **La primera parte se confirma; la segunda no.**

Eso no invalida el hallazgo, lo **refina**: lo que había no era «margen recuperable», era **un número
inflado por el instrumento**. El margen de +1,74 que el enunciado contaba **no existía**.

| | enunciado | medido |
| --- | ---: | ---: |
| nota con embeddings | 0,5645 | 0,5645 (confirmado) |
| nota con 3 componentes | **0,6404** → esperaba subida | **0,5265** → **bajada** |
| Δ | +0,0759 | **−0,0380** |
| puntos | +0,30 | **−0,15** |

**El 0,6404 del enunciado era de otro denominador y de otro método**: 50 tareas (3 de 7 categorías) y
`puntuar_una`, sin calibración. Reproducido con el mismo método da 0,6384. Su explicación completa
está en [`contraste-p1-v90.md`](contraste-p1-v90.md).

## Lo que la ronda gana aunque la cifra baje

1. **El ítem deja de mentir.** Vale 0,5265 medido con lo que R84 exige, no 0,5645 medido con un juez
   de una componente.
2. **Se descubre por qué la política activa está mal elegida**, con tabla por categoría: pierde 6 de 7.
3. **Se descubre que el margen que el enunciado contaba no era margen**, lo que cambia las rutas de
   §4.3: la ruta A no da +2,55, da **−0,15** en este ítem.
4. **R136 queda con dientes**: siete ítems marcados y la puerta exigiendo que cada uno esté nombrado en
   un ADR.

## Lo que esto le hace a las rutas de la ronda

| ruta | techo declarado en §4.3 | corrección tras medir |
| --- | ---: | --- |
| **A** · los 3 ítems stale | **+2,55** | **este ítem resta −0,15**; los otros dos siguen por medir (fase 3) |
| B · el pool de 2 | +1,00 a +2,50 | sin cambios, fase 4 |
| C · el ítem compuesto | +2,00 | sin cambios, cambio de régimen |
| D · latencia sola | +3,00 | sin cambios, fase 3; depende de R139 |

**R38 pide +2,00 y la ruta A ya no los promete.** Si las fases 3, 4 y 5 no compensan, el ADR de techo
estructural (R46) se escribe con esta tabla, y el umbral no se toca.
