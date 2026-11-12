# Fase 7 · cierre · los seis ítems del contrato, re-medidos juntos

> **Ronda 92** · tickets **T61–T68** · 8 tickets · **283 generaciones** en 18 min
> Capacidad **63,46 → 68,23** (**+4,77**). R38 pide **+2,00 sobre 68,92** → **no cumple**.

| ticket | estado | artefacto | qué deja |
| --- | --- | --- | --- |
| **T61** | cerrado | examples/calidad-banco-v92-analisis.json | `calidad_del_banco` 0,5049 con el contrato, 0,5646 sin él (§2) |
| **T62** | cerrado | docs/operations/items-contrato-v92.md | `capacidad_solo_tejido` no medible: una célula sola no mide el tejido (§5) |
| **T63** | cerrado | docs/operations/items-contrato-v92.md | `tareas_compuestas_resueltas`: 244 generaciones, `propuesta_con_ADR` (§6) |
| **T64** | cerrado | docs/operations/items-contrato-v92.md | `acierto` 0,35 y 6 de 7 categorías; creatividad da 0/20 (§8) |
| **T65** | cerrado | examples/capacity-contratos-v92.json | dos contratos declarados, sub-totales publicados y sumados (R152) |
| **T66** | cerrado | scripts/compute-capacity.py | `medida_v92_del_producto()`: los seis ítems se cobran de la medición |
| **T67** | cerrado | docs/operations/items-contrato-v92.md | el delta por ítem: +4,774, no +8,58 (§3) |
| **T68** | cerrado | docs/operations/fase-7-closures-v92.md | esta acta |

## 1 · El resultado en una línea

**63,46 + 4,77 = 68,23.** La palanca era real —el producto no mandaba la instrucción y ahora la
manda— pero vale **4,77 puntos, no los 8,58 que el presupuesto calculaba**, porque **tres ítems
bajaron**.

## 2 · Los tres que bajaron, y por qué

| ítem | antes | ahora | delta | motivo |
| --- | ---: | ---: | ---: | --- |
| `calidad_del_banco` | 0,5645 | 0,5049 | **−0,238** | acortar cuesta nota: 0,06 medido sobre 140 tareas |
| `acierto_del_banco` | 0,6449 | 0,3500 | **−0,590** | 14 de 140 pasan el umbral de 0,70 en vez de 90 |
| `throughput` | 0,2350 (9,4 t/s) | 0,0138 (0,55 t/s) | **−0,442** | el 9,4 t/s de la ronda 13 no se reproduce aquí |

**El `throughput` es el más grave de los tres**, y no por el contrato: por la fuente. Un artefacto de
la ronda 13 daba **17 veces** lo que este equipo hace. R153 lo sospechaba y esta fase lo mide.

## 3 · Lo que la fase 6 dijo y esta fase corrige

La fase 6 concluyó «acortar no cuesta nota» con **20 tareas** (Δ −0,0041). Con **140** cuesta
**−0,0596**. Las dos mediciones son correctas y **no se contradicen: la primera no tenía potencia**.
Con 20 tareas, una diferencia de 0,06 en una nota que oscila entre 0,25 y 0,69 queda dentro del ruido.

Se publica la corrección con el nombre del defecto: **es R126 aplicado al tamaño de muestra.** El
banco de 20 sirvió para decidir una curva; no sirve para decidir una nota, y esta fase no lo usó para
eso.

## 4 · La ley de latencia, confirmada con 140

`latencia ≈ 60,61 ms/token + 73,47 ms`, **R² = 0,9984**, 138 de 140 tareas dentro del 15 %. La de la
fase 4 era `55,71 + 66,43` con R² 0,9988 sobre 20 muestras: **+8,8 % de pendiente**, que es
estabilidad, no deriva.

Y una corrección de método que se anota: comparar el `p50` de latencia con la **media** de tokens da
un cociente de 0,595 que parece refutar la ley. No la refuta: mezcla la tarea mediana con el recuento
medio. La comprobación válida es pareja a pareja.

## 5 · Lo que no se cobra y sigue con contrato viejo

`capacidad_solo_tejido` (0,375000, `p = 0,7266`, **no medible** por R126) y
`tareas_compuestas_resueltas` (0,028689, `V90-4`). Los dos miden **el tejido contra una célula sola**
y una célula sola no puede medirlos. Sus valores no cambian y su contrato está declarado en
`examples/capacity-contratos-v92.json`, con los sub-totales publicados para que la suma no mezcle dos
sistemas a escondidas.

## 6 · Deudas con nombre y precio

- **`throughput` con su fuente real**: ya está, y resta. Lo que queda es que el ítem **nunca** vuelva
  a leerse de un artefacto de otra máquina; R153 lo impide desde esta ronda.
- **Creatividad da 0/20 con el contrato**: el juez premia longitud condicionada a contenido. Se
  declara y no se toca (R14). Si se quiere medir creatividad con respuestas breves hace falta **otro
  juez**, y eso es una ronda con su ADR.
- **El banco de 20 no tiene potencia para notas**: cualquier afirmación sobre `calidad_del_banco`
  exige las 140. Anotado para que no vuelva a pasar.
- **`tareas_compuestas_resueltas`**: 244 generaciones, `propuesta_con_ADR`.

## 7 · Verificación

```bash
.venv/Scripts/python.exe scripts/measure-banco-v92.py --seco
.venv/Scripts/python.exe scripts/measure-banco-v92.py
.venv/Scripts/python.exe scripts/analiza-banco-v92.py
.venv/Scripts/python.exe scripts/build-capacity-contratos-v92.py
.venv/Scripts/python.exe scripts/compute-capacity.py --quiet   # CAPACIDAD: 68.23
python scripts/check-fase.py 7 && python scripts/check-constancia.py
```

Cifras al cerrar la fase: **68,23** de capacidad · **406** generaciones declaradas en la ronda,
**363** gastadas · **140** tareas por brazo.
