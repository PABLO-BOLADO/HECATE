# La rampa de `tareas_compuestas_resueltas` · derivada, no tecleada

> **Ronda 89, T13, T17 y T18.** **R133** ([ADR 0165](../adr/0165-condition-derivation.md)), **R67** y
> **R68**.
>
> **Todas las tablas de este documento las produce `scripts/rampa-ticks.py`.** Ninguna se ha tecleado.

## 1 · La función del ítem, leída del código (T13)

`scripts/compute-capacity.py::valor_del_banco_compuesto()`, sin interpretación:

```python
base = int(banco_base["tejido_resuelve"]) / total
confirman = sum(1 for _, banco in leidos if float(banco["p_binomial"]) < P_CONFIRMA)
fraccion = confirman / len(BANCOS_COMPUESTOS)  # siempre /4
valor = acotar(base * fraccion)
```

$$\text{valor} = \frac{\text{tejido\_resuelve}}{\text{tareas}} \times \frac{\text{confirman}}{4}$$

**Tres cosas que la fórmula implica y que no son obvias:**

1. **La base es `tejido_resuelve / tareas` ≤ 1.** El tejido no puede resolver más tareas que las que
   tiene el banco, así que **la base está acotada por 1** y no hay forma de superarla.
2. **El denominador de la confirmación es siempre 4**, aunque solo exista un banco: un efecto medido
   en un solo banco no es un efecto reproducido (R68).
3. **El ítem no vale su `estado`.** Vale `estado / 4` cuando confirma un banco de cuatro. Eso es lo
   que hizo imposible la condición del ADR 0159.

## 2 · El estado de los cuatro bancos (T16)

De `examples/bancos-compuestos-v89.json`, generado por `scripts/estado-tejido-v89.py`:

| banco | tejido / tareas | fracción | `p` | ¿confirma (`p<0,05`)? |
| --- | ---: | ---: | ---: | --- |
| `collective-intelligence-v78-p1.json` | **7 / 61** | 0,114754 | **0,007812** | **sí** |
| `collective-intelligence-v78-val-p1.json` | 1 / 49 | 0,020408 | 0,500 | no |
| `collective-intelligence-v79-ciego-1-p1.json` | 3 / 50 | 0,060000 | 0,125 | no |
| `collective-intelligence-v79-ciego-2-p1.json` | 1 / 59 | 0,016949 | 0,500 | no |

**Mejor célula sola en los cuatro: 0 tareas.** Es decir, las 7 + 1 + 3 + 1 tareas que resuelve el
tejido **ninguna célula las resuelve**, que es la condición de R57 y R116.

## 3 · Por qué solo confirma uno (T17)

**El banco que confirma es exactamente el que se construyó para encontrar el efecto.** Los tres que
**no** confirman son los que no se construyeron para eso: el de validación (ronda 78) y los dos
ciegos (ronda 79).

| banco | construido para | `p` | ¿confirma? |
| --- | --- | ---: | --- |
| `v78-p1` | **buscar el efecto** (ampliado) | 0,0078 | sí |
| `v78-val-p1` | validar en tareas independientes | 0,500 | no |
| `v79-ciego-1-p1` | replicar a ciegas | 0,125 | no |
| `v79-ciego-2-p1` | replicar a ciegas | 0,500 | no |

**Esto no es una opinión: es la firma del defecto que la ronda 79 documentó.** Un banco que se
construye sabiendo el resultado encuentra el resultado. El ítem **hace bien** en pagar 1 de 4: es lo
que impide que un efecto de un solo banco se presente como reproducido.

**Y fija el techo de esta ronda:** mientras los tres bancos independientes no confirmen, el ítem no
pasa de `1/4` de su base, y su techo absoluto es **0,25**.

## 4 · La rampa, generada (T18)

`python scripts/rampa-ticks.py`, salida literal:

```
banco base      examples/collective-intelligence-v78-p1.json
base actual     7/61 = 0.114754
bancos          4 declarados en BANCOS_COMPUESTOS
peso del item   0.04  (1 punto de estado = 4.0 puntos de capacidad)
objetivo        0.53

  k  fraccion  valor hoy  techo b=1  pts hoy  pts techo  base nec.  tareas  ?
  1    0.2500   0.028689     0.2500   0.1148     1.0000          -       -  IMPOSIBLE
  2    0.5000   0.057377     0.5000   0.2295     2.0000          -       -  IMPOSIBLE
  3    0.7500   0.086066     0.7500   0.3443     3.0000     0.7067      44  si
  4    1.0000   0.114754     1.0000   0.4590     4.0000     0.5300      33  si
```

| `k` bancos | valor con la base de hoy | **techo si `base=1`** | puntos hoy | **puntos en el techo** | base para 0,53 | tareas / 61 | ¿alcanzable? |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **1** (hoy) | 0,028689 | **0,25** | 0,1148 | **1,00** | — | — | **NO** |
| **2** | 0,057377 | **0,50** | 0,2295 | **2,00** | — | — | **NO** |
| **3** | 0,086066 | 0,75 | 0,3443 | **3,00** | **0,7067** | **44** | sí |
| **4** | 0,114754 | 1,00 | 0,4590 | **4,00** | **0,5300** | **33** | sí |

$$\text{base necesaria} = \frac{0{,}53}{k/4} = \frac{2{,}12}{k}$$

**Con `k = 1` haría falta una base de 2,12 y con `k = 2` de 1,06: las dos por encima de 1, que es el
máximo físico.** De ahí «imposible».

## 5 · La rampa realista, en puntos de capacidad (T18)

Con la base de hoy (`0,114754`), lo que el ítem aporta en cada escenario, con su peso `0,04`:

| escenario | valor del ítem | aporta | Δ contra hoy |
| --- | ---: | ---: | ---: |
| hoy (1 de 4, base 7/61) | 0,0287 | **0,115** | — |
| 2 de 4 con la base de hoy | 0,0574 | 0,229 | +0,115 |
| 3 de 4 con la base de hoy | 0,0861 | 0,344 | +0,229 |
| 4 de 4 con la base de hoy | 0,1148 | 0,459 | +0,344 |
| 2 de 4 y la base a 1,0 | 0,5000 | 2,000 | **+1,885** |
| 3 de 4 y la base a 1,0 | 0,7500 | 3,000 | **+2,885** |
| 4 de 4 y la base a 1,0 | 1,0000 | 4,000 | **+3,885** |

**Las cuatro primeras filas son las que están al alcance de una ronda que consiga reproducir el
efecto sin cambiar el banco base: mueven entre +0,115 y +0,344 puntos.** Las tres últimas exigen
además que el tejido resuelva el 100 % del banco base, que es otro trabajo.

**Ninguna fila intermedia llega a +2,00 salvo las dos últimas del segundo bloque.** Por eso la ruta
al ítem no es «subir el estado»: es **conseguir confirmaciones y subir la base**.

## 6 · Lo que esta tabla cierra

| afirmación que se hizo | lo que la tabla dice |
| --- | --- |
| «el ítem pasa de 0,029 a 0,53 y aporta +2,00» (ADR 0159) | **imposible con 1 o 2 bancos**: techo 0,25 y 0,50 |
| «hacen falta 3/4 y 44/61» | **correcto**, y `44` sale de `ceil(0,7067 × 61)` |
| «con 4/4 basta 33/61» | **correcto**: `ceil(0,53 × 61) = 33` |
| la columna «puntos» del prompt 89: `3,00 / 1,80 / 0,90 / 0,00` | **no sale de la fórmula**: es `1,00 / 2,00 / 3,00 / 4,00` |

## Procedencia

| dato | comando |
| --- | --- |
| la tabla de la rampa | `python scripts/rampa-ticks.py` |
| la misma, en JSON | `python scripts/rampa-ticks.py --json` → `examples/rampa-ticks-v89.json` |
| el estado de los cuatro bancos | `python scripts/estado-tejido-v89.py` → `examples/bancos-compuestos-v89.json` |
| la fórmula del ítem | `scripts/compute-capacity.py::valor_del_banco_compuesto()` |
| el peso `0,04` | `scripts/compute-capacity.py`, `PESOS` |

---

## El valor medido del ítem (fase 4, T60)

La rampa de arriba se generó con la base de la ronda 88. La fase 4 la volvió a medir sobre los cuatro
bancos compuestos, con la verificación cruzada en lugar del consenso:

| campo | valor |
|---|---:|
| base (`resuelve / tareas` en el primer banco) | **8/61 = 0,131148** |
| bancos que confirman | **1 de 4** |
| **valor del ítem hoy** | **0,032787** (antes 0,028689) |

| bancos que confirman | valor del ítem | ¿llega a 0,53? |
|---:|---:|---|
| **1** (hoy) | **0,032787** | **no** — exigiría una base de 2,12 |
| 2 | 0,065574 | **no** — exigiría una base de 1,06 |
| 3 | 0,098361 | no, con esta base |
| 4 | 0,131148 | no, con esta base |

**La errata del ADR 0165 sigue vigente y este dato no la corrige hacia arriba:** con una o dos
confirmaciones, **ninguna base menor que 2,12** llega a 0,53. La condición del ADR 0159 sigue siendo
imposible por esa vía, y la fase 4 lo confirma con la medición en la mano (ADR 0172).

**El valor sube de 0,028689 a 0,032787** porque la verificación resuelve una tarea más en el banco
base. Es real y es pequeño: en puntos de capacidad, prácticamente nulo.
