# Fase 5 · cierre · el throughput, con el protocolo de la latencia

> **Ronda 92** · tickets **T44–T51** · 8 tickets · **0 generaciones nuevas**
> Reusa las 40 muestras de la fase 3, igual que la fase 4

## 1 · El defecto que esta fase cierra

El ítem `throughput` de la fórmula leía `examples/aapi-latency.json` de la **ronda 77**: otro
protocolo y trece rondas de antigüedad. Un cociente entre dos medidas hechas con instrumentos
distintos mide el instrumento, no el sistema. R153 lo prohíbe: el `throughput` se mide con **el
mismo arnés y el mismo protocolo** que la latencia, y la identidad aritmética entre los dos tiene que
cuadrar a ±15 %.

Los dos artefactos lo declaran ahora con el mismo nombre: `scripts/measure-binario-v92.py`. **No
pasa por campo ausente**: pasa por igualdad, que es lo único que compara.

## 2 · El resultado

| | con instrucción | sin instrucción |
| --- | ---: | ---: |
| tokens totales | 626 | 1 912 |
| tiempo total | 36 202 ms | 109 898 ms |
| **throughput agregado** | **17,292 t/s** | **17,398 t/s** |
| p50 de las cinco corridas | 17,186 | 17,539 |
| rango de las corridas | 16,005 – 17,843 | 16,389 – 17,973 |

**Cociente con/sin = 0,994.** Amplitud entre corridas: 11,0 %.

## 3 · El hallazgo: el throughput **no se mueve**

Es la cifra que esta fase tenía que producir, y contradice la predicción.

La instrucción baja los tokens **3,05×** (95,6 → 31,3) y baja la latencia **3,04×** (5 495 → 1 810
ms). Las dos cosas caen casi exactamente en la misma proporción, así que el cociente entre ellas
—que es el throughput— **no cambia**.

La explicación es la ley de la fase 4. Si `latencia = a·tokens + b`, entonces

```
throughput = 1000 · tokens / latencia = 1000 · tokens / (a·tokens + b)
```

y para muchas tareas con `b` pequeño comparado con `a·tokens`, eso tiende a `1000/a`. Es decir:
**el throughput depende de a qué ritmo produce tokens el motor, no de cuántos tokens se le pidan**.
Una instrucción que hace que el modelo conteste en vez de divagar no lo hace más rápido: hace que
termine antes. Que no es lo mismo, aunque las dos cosas se vean como «tarda menos».

## 4 · P4 · **falsada en su dirección**

> *Predicción:* `throughput` sube de 0,2350 a **≥ 0,47** (el doble). *Falsación:* `< 0,35`.

**En las unidades de la fórmula: `no_contrastable`.** P4 está escrita en unidades normalizadas por
el suelo del motor, que esta fase no mide. Producir esa cifra sin el suelo sería fabricarla.

**En tokens por segundo: `falsada_en_la_direccion`.** La predicción dice que el throughput sube; el
cociente medido es **0,994**, es decir que no sube. No es que suba poco: es que no se mueve.

Y esto tiene una consecuencia sobre la palanca que hay que publicar: el desglose de la ronda 91
atribuía **1,53 puntos** de los 4,115 al ítem `throughput`. **Esa parte queda falsada.** Los ítems
que sí se mueven son `latencia_p50` (3,04×) y `tokens_por_tarea` (3,05×), que son los mismos hechos
contados dos veces.

## 5 · La identidad, comprobada donde se puede

| configuración | medido | predicho por la ley | desvío | R² de la ley |
| --- | ---: | ---: | ---: | ---: |
| con instrucción | 17,292 t/s | 17,951 t/s | **−3,67 %** | 0,9988 |
| sin instrucción | 17,398 t/s | 13,350 t/s | +30,32 % | 0,2399 |

**La identidad se exige sobre la primera y se declara la segunda.**

La razón no es elegir la que cuadra: es que la identidad compara el `throughput` con `1000/pendiente`
de un **ajuste**, y ese contraste solo tiene sentido si el ajuste es una ley. En el brazo sin
instrucción las veinte muestras están entre 88 y 96 tokens: no hay rango en `x`, el R² es 0,24 y la
pendiente **no predice** un throughput. Pedirle la identidad a ese ajuste sería pedirle peras al
olmo y después llamar «fallo del throughput» a un fallo de la ley.

Si **ninguna** de las dos hubiera tenido R² ≥ 0,90 el script sale con error en vez de devolver
`true` por vacío — un verde que no compara con nada es lo que R1 prohíbe.

## 6 · Las cinco corridas, y qué son de verdad

R153 pide cinco corridas «como R139». Lo que hay son **veinte muestras por configuración, una por
tarea**, no cinco repeticiones de la misma tarea. Así que las cinco corridas se construyen
**particionando** las veinte muestras en cinco grupos disjuntos de cuatro, repartidos por posición
en el volcado (que ya viene en orden de hash, R72).

> **Estas cinco corridas no son cinco repeticiones y se declara.** Cinco repeticiones de la misma
> tarea miden la **repetibilidad del instrumento**; cinco grupos de tareas distintas miden la
> **variación entre tareas**, que es otra cosa y es mayor. El rango de 11,0 % que sale aquí es un
> **techo** de la dispersión, no la dispersión.

Es la misma deuda que la fase 4 declaró con su precio: 5 repeticiones × 4 tareas × 2 configuraciones
= **40 generaciones**, y el presupuesto se declaró en 120. Va a la ronda 93.

## 7 · Lo que la fase deja anotado

- **El ítem `throughput` no debería estar en `items_que_mueve` de esta palanca.** El artefacto
  `examples/palancas-v92.json` lo sigue listando con 1,53 puntos; corregirlo es una decisión de la
  fase 7, donde se re-miden los seis ítems juntos (R152), no de esta.
- **El throughput de 17,3 t/s no es comparable con el de `aapi-latency.json`** de la ronda 77: son
  modelos distintos, motores distintos y máquinas distintas. La comparación válida es la de esta
  sesión, 17,398 → 17,292.
- **El `--n-predict 96` no limita el throughput.** Con `b` pequeño, el throughput tiende a `1000/a`
  y `a` es del motor. Cambiar el tope mueve los tokens y la latencia en la misma proporción.

## 8 · Verificación

```bash
.venv/Scripts/python.exe scripts/analiza-throughput-v92.py
.venv/Scripts/python.exe scripts/check-rules.py --solo-throughput-con-latencia
```

Artefacto: `examples/throughput-v92.json`, con las diez corridas (cinco por configuración), el
rango, las dos identidades y la declaración de qué son las corridas.

Cifras al cerrar la fase: 132 pasos · **811** documentos · 187 ADR · 1 420 tests de Rust · 927 de
Python · **40** generaciones gastadas de las 120 declaradas.

## 9 · Los tickets

| ticket | estado | artefacto | qué deja |
| --- | --- | --- | --- |
| **T44** | cerrado | docs/operations/fase-5-closures-v92.md | el estado de la fuente: api-latency.json de la ronda 77, otro protocolo (§1) |
| **T45** | cerrado | examples/throughput-v92.json | la identidad aritmética, comprobada donde es una ley (§5) |
| **T46** | cerrado | examples/throughput-v92.json | el throughput con instrucción: 17,292 t/s (§2) |
| **T47** | cerrado | examples/throughput-v92.json | el throughput sin instrucción: 17,398 t/s (§2) |
| **T48** | cerrado | docs/operations/fase-5-closures-v92.md | P4: falsada en su dirección (§4) |
| **T49** | cerrado | examples/throughput-v92.json | el escalado medido: 11,0 % de amplitud entre corridas (§6) |
| **T50** | cerrado | examples/throughput-v92.json | el artefacto completo, con las diez corridas |
| **T51** | cerrado | docs/operations/fase-5-closures-v92.md | esta acta |
