# Manifestación de los cuatro ejes · ronda 91

> R78: la inteligencia del tejido se mide en cuatro ejes, no en uno. R126: cada eje declara su
> resolución y no se afirma nada por debajo. R144: un eje cuya curva lo desmiente sale de la fórmula.
> Esta ronda añade una pregunta que ninguna anterior había hecho: **¿siguen midiendo si las respuestas
> son cortas?**

## 0 · Qué cambia respecto de la ronda 90

| eje | `v4.3.8` | ronda 91 | por qué cambió |
| --- | ---: | ---: | --- |
| capacidad | 0,375000 | **1,000000 · p = 0,125** | respuestas cortas: 4-0 en vez de 3-5 |
| cobertura/coste | 0,671403 | **0,690303** | respuestas cortas |
| coherencia | 0,375000 · retirada | **retirada** | su control sigue dando `efecto real (negativo)` |
| versatilidad | 0,200000 | **0,200000** | no se ha re-medido: su banco no cambia |

**Ninguno de estos números mejora la capacidad.** El de capacidad pasa de 0,375 a 1,0, pero su `p`
también: 0,7266 → 0,125. **Sigue sin ser medible** (R126), y por eso no se cobra nada. Un eje que se
duplica al cambiar de banco o de formato y no cruza el umbral de significación no ha mejorado: ha
cambiado de muestra.

## 1 · T55 · los cuatro ejes con el instrumento nuevo

| eje | banco 1 | banco 2 | control negativo | nivel (R59) | cuello | resolución (R126) | ¿cuenta? | ¿invertido? |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| `capacidad_solo_tejido` | `ciego-1-v82` (80) | `ciego-2-v82` (60) | `efecto real` | **no manifiesta** | 4 discordantes de 80 | **0,7500** | sí, **no medible** | no |
| `cobertura_coste` | `ciego-1-v82` (80) | — | `efecto real` | manifiesta parcial | el cociente divide por coste | **0,0620** | **no** (R144) | **sí** |
| `coherencia` | `ciego-1-v82` (80) | — | **`efecto real (negativo)`** | no manifiesta | denominador | — | **no** (R121) | — |
| `versatilidad` | `ciego-1-v82` (80) | `ciego-2-v82` (60) | `fragil` | no manifiesta | 1 de 5 categorías | **1,0000** | sí | no |

$$\sum \text{resolución} = 0{,}7500 + 0{,}0620 + 1{,}0000 = \mathbf{1{,}8120} < 2{,}00 = R38$$

La suma **no cambia** respecto de la ronda 90: retirar `cobertura_coste` (fase 4) quita su aporte a
la fórmula pero **no su resolución** de la suma, porque el eje sigue medido aunque no cuente. Si se
quitara también su resolución, la suma bajaría a 1,75 y la ronda se estaría dando una ventaja por
haber retirado un instrumento malo.

## 2 · T56 · el control negativo por eje, re-hecho con las notas cortas (R92)

El control **no se hereda**: se vuelve a medir con las respuestas del formato corto y la misma
semilla. Un control medido con otras respuestas no gobierna el eje nuevo.

| eje | señal real | señal barajada | caída | barajado | desenlace (R75) |
| --- | ---: | ---: | ---: | --- | --- |
| `capacidad_solo_tejido` | **1,000000** | 0,500000 | **+0,500000** | tarea (5 desplazamientos) | **`efecto real`** |
| `cobertura_coste` | **0,690303** | 0,5 (estructural) | +0,190303 | tarea | `efecto real` |
| `coherencia` | 0,375000 | 0,520833 | **−0,145833** | uso | **`efecto real (negativo)`** |
| `versatilidad` | 0,200000 | — | — | — | `fragil` |

**El control de capacidad sobrevive al cambio de formato:** barajar la tarea devuelve exactamente
0,5 —lo que da el azar cuando los dos lados aciertan lo mismo— y la señal real se queda en 1,0. La
señal es real; lo que no alcanza es la **muestra** (4 discordantes).

`coherencia` sigue con el barajado **por encima** de la señal real. Ese eje mide menos que tirar un
dado, y por eso vale 0 en la fórmula desde la ronda 87 (R121).

## 3 · T57 · la coherencia, con el denominador viejo y el nuevo

**No se mezclan** (R123). El denominador de la coherencia es cuántas células se consultan, y esta
ronda consulta **2** donde las anteriores consultaban **3**:

| denominador | `supervivientes / consultadas` | ¿se publica? |
| ---: | ---: | --- |
| 3 (ronda 87) | 0,375000 | **no**: es de otro tamaño de consulta |
| 2 (vigente) | 0,375000 | **sí** |

Coinciden porque el numerador baja en la misma proporción, pero **eso no las hace comparables**: con
otro denominador la misma cantidad de residuo da otro cociente. R123 prohíbe la comparación y aquí
solo se publica la del denominador vigente. El eje **no vuelve a la fórmula** (sigue retirado por su
control).

## 4 · T58 · `capacidad_solo_tejido` con las respuestas cortas

Medido sobre `ciego-1-v82.json` (80 tareas) con el formato corto, `k = 2` (R140: el tamaño que el
tejido usa) y el juez vigente.

| | `v4.3.8` (respuestas largas) | ronda 91 (respuestas cortas) |
| --- | ---: | ---: |
| solo tejido | 3 | **4** |
| solo router | 5 | **0** |
| ambas | — | 32 |
| ninguna | — | 44 |
| estado | 0,375000 | **1,000000** |
| `p` (McNemar exacto) | 0,7266 | **0,1250** |
| tokens/tarea del tejido | — | 32,90 |
| **¿medible?** | **no** | **no** |

**El tejido gana 4-0 y sigue sin ser medible.** Con cuatro discordantes, el `p` exacto de dos colas
es 2 × (1/2)⁴ = **0,125**. R126 prohíbe afirmar nada por debajo de la resolución, y el criterio de
R73 es `p < 0,05`: hacen falta al menos **6** discordantes todos a favor (2 × (1/2)⁶ = 0,031).

Y hay algo que decir con esas palabras: **44 de 80 tareas no las resuelve nadie** con el formato
corto. El formato corto hace que el tejido y el router empaten casi siempre —32 tareas donde ambos
aciertan, 44 donde ambos fallan— y el eje pierde su muestra. Es el mismo fenómeno que la ronda 89
documentó con la versatilidad: **un cambio que iguala a los dos contendientes destruye el eje que los
compara**, y eso no es una mejora del eje.

## 5 · T59 · `tareas_compuestas_resueltas` con las respuestas cortas — **no se mide**

**Declarado, no ejecutado** (R124). Su banco es `collective-intelligence-v78-p1.json` —61 tareas con
roles, nichos y multipotencial— y re-medirlo con el formato corto exige **244 generaciones** más el
calentamiento, sobre una estructura que el medidor de esta fase no toca.

```bash
.venv/Scripts/python.exe scripts/measure-ejes-cortos-v91.py --compuestas
```

`V90-4` **se re-declara** con su comando literal en lugar de cerrarse. El ítem sigue valiendo lo que
valía (0,028689) y **no se rellena el hueco con un número**.

## 6 · T60 · la ganancia por categoría (R115)

Criterio **≥3 categorías con ≥+6 puntos**, declarado sin mover.

| categoría | n | tejido | router | ganancia |
| --- | ---: | ---: | ---: | ---: |
| matemáticas | 20 | 0,7332 | 0,6735 | **+5,97** |
| uso de herramientas | 20 | 0,6341 | 0,6046 | **+2,94** |
| creatividad | 20 | 0,3258 | 0,3258 | **+0,00** |
| código | 20 | 0,6009 | 0,6245 | **−2,36** |

**R115 no se cumple: 0 de 3.** Y el detalle importa más que el agregado: matemáticas se queda en
**+5,97**, a **tres centésimas** del umbral. Que el mejor resultado de la ronda esté a 0,03 de un
criterio que no se mueve es exactamente lo que el criterio existe para capturar — si se hubiera
redondeado «+6», la ronda se habría apuntado un cumplimiento que no tiene.

## 7 · Lo que esta re-medición deja dicho

1. **Un eje puede pasar de 0,375 a 1,000 y seguir siendo el mismo cero.** Lo que decide es el `p`,
   no la razón. Cambiar de formato movió la razón de 3:5 a 4:0 y dejó el `p` en 0,125.
2. **El formato corto destruye la muestra del eje de capacidad**: 44 de 80 tareas no las resuelve
   nadie. Un eje que compara dos formas de componer necesita tareas donde componer sirva.
3. **La trampa de esta fase era reutilizar el volcado de 140 tareas** en el banco de 80. Se midió en
   el banco correcto y costó 166 generaciones; habría costado cero y habría sido un número inventado.
4. **El router es la primera célula sola**, no el ganador por self-consistency. La primera versión de
   este análisis usó el segundo y publicó `cobertura_coste = 0,500`, que era un cociente con el
   denominador cambiado. Se corrigió antes de publicar, y se corrigió la **definición**, no el número.
