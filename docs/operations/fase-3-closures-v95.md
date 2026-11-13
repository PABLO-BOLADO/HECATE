# Cierre de la fase 3 · H2 · el eje, medido de una vez

> **Ronda 95** · fase 3 · tickets **T25–T34** · 10 de 10 cerrados · **0 generaciones de 140
> declaradas** · presupuesto **devuelto**.
>
> Artefactos: [`presupuesto-v95.md`](presupuesto-v95.md) ·
> [`eje-capacidad-v95.json`](../../examples/eje-capacidad-v95.json) ·
> [`measure-eje-v95.py`](../../scripts/measure-eje-v95.py) · [ADR 0211](../adr/0211-el-eje-mide-empate.md).

## 1 · Los diez tickets

| ticket | estado | artefacto | qué | cifra |
| --- | --- | --- | --- | ---: |
| **T25** | cerrado | [`presupuesto-v95.md`](presupuesto-v95.md) | el presupuesto, declarado y leído | **440** leído |
| **T26** | cerrado | [`presupuesto-v95.md`](presupuesto-v95.md) §3 | los dos bancos, sellados | `a64c19bf…` · `40b883d4…` |
| **T27** | cerrado | [`measure-eje-v95.py`](../../scripts/measure-eje-v95.py) | el medidor, con `--limite` | seco: 2 tareas, 0 gen |
| **T28** | cerrado | [`eje-capacidad-v95.json`](../../examples/eje-capacidad-v95.json) | la medición | **140 tareas · 0 gen** |
| **T29** | cerrado | [`eje-capacidad-v95.json`](../../examples/eje-capacidad-v95.json) | la binomial de dos colas | 83 de 140 → `p=0,0342` |
| **T30** | cerrado | [`eje-capacidad-v95.json`](../../examples/eje-capacidad-v95.json) | el artefacto publicado | estado **0,5000** · `p` **1,0** |
| **T31** | cerrado | [`eje-capacidad-v95.json`](../../examples/eje-capacidad-v95.json) | P7 contrastada | **cumplida**, con desviación |
| **T32** | cerrado | [ADR 0211](../adr/0211-el-eje-mide-empate.md) §3 | no medible, con su precio | converge a 0,50 |
| **T33** | cerrado | [ADR 0211](../adr/0211-el-eje-mide-empate.md) | el cambio de cobertura (R14) | **no es cambio de instrumento** |
| **T34** | cerrado | [`presupuesto-v95.md`](presupuesto-v95.md) §4 | el presupuesto ejecutado | **0 de 140**, devueltas |

## 2 · El hecho que ordena la fase

| comprobación | resultado |
| --- | --- |
| banco ciego 1 | **80** tareas |
| banco ciego 2 | **60** tareas |
| unión | **140**, disjuntas, **= banco canónico** |
| `emergence-raw-v2.json` | **840 filas = 140 × 6 células** |
| ¿cubre los dos bancos? | **sí, entero** |

**Las respuestas estaban en disco desde la ronda 79.** El artefacto `v87` se midió sobre 80 tareas y
nunca sobre las 140. **La fase 3 costó 0 generaciones, no 140.**

## 3 · P7, contrastada

> **P7** · el eje de capacidad se mide con 140 generaciones y **publica su `p`**. Criterio de
> falsación: no se mide → `propuesta_con_ADR` con las generaciones disponibles escritas.

**Cumplida en lo esencial y con una desviación declarada:** el eje **se mide**, sobre **140 tareas**,
y **publica su `p`**. Lo que no se cumple es el número de generaciones: **0 en vez de 140**. La
desviación va a favor del presupuesto y se publica con su motivo (R166).

## 4 · El resultado

$$11 \text{ de } 22 \;\Rightarrow\; \text{estado} = \frac{11}{11+11} = \mathbf{0{,}5000} \qquad p = \mathbf{1{,}0000}$$

| | v87 (80 tareas) | **v95 (140 tareas)** |
| --- | ---: | ---: |
| discordantes | 8 | **22** |
| gana el tejido | 3 | **11** |
| gana la mejor célula | 5 | **11** |
| estado | 0,3750 | **0,5000** |
| `p` | 0,7266 | **1,0000** |
| control negativo | cae a 0 | **cae a 0** |
| desenlace | efecto real | **efecto real** |

**El tejido y la mejor célula ganan las mismas once tareas.** La señal existe (el control negativo la
destruye al barajar) y **no hay ventaja**.

### La resolución, que es lo que faltaba publicar

| tareas | hace falta | proporción exigida | ¿alcanza el 50 %? |
| ---: | ---: | ---: | :---: |
| 140 | 83 | 59,29 % | **no** |
| 400 | 221 | 55,25 % | no |
| ∞ | — | **50,00 %** | **nunca** |

**La proporción exigida converge a 0,50 y el tejido está en 0,50.** Con ventaja nula, **ningún tamaño
de muestra da `p < 0,05`**. La frase de las cuatro rondas anteriores —«no medible por falta de
resolución»— era **falsa con 140 tareas**: el eje es medible y mide **empate**.

## 5 · Lo que se cobra, y con qué condiciones

$$\Delta = (0{,}5000 - 0{,}3750) \times 0{,}06 \times 100 = \mathbf{+0{,}7500}$$

**Se publica y se cobra, con `medible: false` y `p: 1.0` escritos en el mismo artefacto.** El motivo:
**la fórmula cobra el nivel, no la significancia**, y cambiar eso después de ver el número sería el
defecto de la ronda 80 con otro nombre. **Lo que no se escribe** es «el tejido supera a la mejor
célula»: sería falso.

**El precio queda escrito en el ADR:** la cifra sube **+0,75** por un eje que **empata**, y quien lea
la cifra sin el ADR creerá que el tejido ganó algo. Es más barato que mentir en el otro sentido.

## 6 · R123 aplicada

| artefacto | qué le pasa |
| --- | --- |
| `eje-capacidad-v87.json` | marcado `superado_por: examples/eje-capacidad-v95.json` |
| `resolucion-ejes-v94.md` §2 y §4 | superado, se anota en la fase 6 |
| «el cuello es el banco: 8 tareas» | **falso**: había 140 disponibles desde la ronda 79 |
| «el presupuesto está gastado» | **falso**: costaba 0, no 140 |

## 7 · Lo que la fase 4 tiene en la mano

- **400 generaciones disponibles** (440 declaradas − 0 ejecutadas − 40 de margen) para las fases 4 y 5.
- **`razonamiento` con `r = 0,66`** con la longitud (ADR 0210): cualquier subida de nota en la fase 4
  tiene que leerse contra ese sesgo, no como una mejora del tejido.
- **la nota después de la primera frase cuesta 0,1014** (ADR 0209): el formato corto paga ese precio
  y hay que demostrar que no.
- el motor está en el puerto **8175**, con `qwen2.5-coder-1.5b-instruct-q4_k_m`, **p95 de 13 s** en
  `codigo` y `depuracion`.
