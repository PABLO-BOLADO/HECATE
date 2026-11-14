# ADR 0213 · El eje se cobra con la cobertura del banco entero

- **Estado:** Aceptado
- **Fecha:** 2026-11-13
- **Ronda:** 95 · fase 6 (T57–T66)
- **Regla que se estrena:** [R167](0040-non-negotiable-rules.md) · el eje se cobra del artefacto que
  cubre el banco sellado entero, y el paso 145 de la puerta lo sujeta
- **Ejecuta:** la decisión del [ADR 0211](0211-el-eje-mide-empate.md) §4, que fijó **cobrar** el
  `0,5000` y dejó el recableado como T55/T57
- **Sustituye a:** la palanca `propuesta_con_ADR` de
  [`resolucion-ejes-v94.md`](../operations/resolucion-ejes-v94.md) §4, que pedía **140
  generaciones** para volver medible el eje. Se pagó con **0**

## 1 · La palanca declarada, pagada, y su resultado

La ronda 94 cerró con esta frase, y con un precio:

> «el cuello es **el banco**: 8 tareas emparejadas, y con 8 solo 8 de 8 da `p < 0,05`»
>
> `comando_literal: .venv/Scripts/python.exe scripts/measure-eje-v95.py --bancos ciego-1,ciego-2 --tareas 140`
> `precio_en_generaciones: 140`

La ronda 95 ejecutó el comando. **Costó 0 generaciones**, no 140: `examples/emergence-raw-v2.json`
ya traía las **840 filas** (140 tareas × 6 células) desde la ronda 79, y lo que faltaba era
**cobertura de la muestra**, no dato nuevo. El presupuesto de 140 se **devolvió entero** (R166).

| | ronda 94 | ronda 95 |
| --- | ---: | ---: |
| tareas | 8 | **140** |
| solo tejido | 3 | **11** |
| solo router | 5 | **11** |
| estado | 0,3750 | **0,5000** |
| `p` (`alfa = 0,05`) | 0,7266 | **1,0000** |
| ¿medible? | no | **no** |
| hace falta para `p < 0,05` | 8 de 8 | **83 de 140** |

**La declaración de la ronda 94 era falsa, y ahora está medido que lo era.** El cuello no era el
banco: con 140 tareas el reparto es **11 contra 11**, el más compatible con el azar que existe. El
cuello es **la prueba**, y ampliar la muestra no la arregla.

## 2 · El error que este ADR corrige, en su primer intento

Mi primer borrador de R167 decía lo contrario de lo que dice ahora:

> «un eje no medible se cobra por la **cota inferior** de sus mediciones, y más cobertura no la sube»

Ese borrador habría dejado la capacidad en **68,52**. **Era falso**, y el argumento que lo desmonta
está en el ADR 0211 §4, escrito por la fase 3 de esta misma ronda:

> *«la fórmula cobra el nivel, no la significancia, y cambiar eso sería cambiar el ítem después de
> ver el número — el defecto de la ronda 80 con otro nombre»*

**La distinción que el borrador confundía:**

| | cambia el banco | cambia la cobertura |
| --- | :---: | :---: |
| lección de la ronda 78 | **sí** | no |
| los dos sellos | cambian | **los mismos** (`a64c19bf…`, `40b883d4…`) |

`ciego-1-v82.json` y `ciego-2-v82.json` tienen **el mismo sello** que cuando se midió sobre 8 tareas.
El instrumento no cambió (mismo juez, mismo volcado, R14). Lo que cambió es **cuánto del banco se
leyó**, y un banco sellado que se lee a medias no es un banco distinto: es un banco **sin terminar de
medir**.

**Cobrar el mínimo habría sido cobrar la cifra de una octava parte del banco** por miedo a que la
cifra subiera. Es el error de la ronda 87 al revés: allí un campo publicado que no se leía dejaba la
cifra **alta**; aquí, cobrar el mínimo la deja **baja por construcción**.

## 3 · La decisión

**El eje se cobra del artefacto que cubre el banco sellado entero.** Para `capacidad_solo_tejido`:

| medición | `n` | estado | `p` | ¿se cobra? |
| --- | ---: | ---: | ---: | :---: |
| `eje-capacidad-v87.json` | 8 | 0,3750 | 0,7266 | **no** — cobertura incompleta |
| `eje-capacidad-v95.json` | 140 | 0,5000 | 1,0000 | **sí** — el banco entero |

$$\Delta = (0{,}5000 - 0{,}3750) \times 0{,}06 \times 100 = \mathbf{+0{,}75}$$

**La capacidad pasa de 68,52 a 69,27.** El `medible: false` y el `p: 1.0` viajan escritos en el
mismo artefacto, como exigió el ADR 0211, para que nadie lea «el tejido ganó» donde dice «el tejido
empató con el doble de precisión».

## 4 · Lo que la regla impide, y lo que no

**Impide lo único que había que impedir:** que la fórmula siga leyendo el artefacto de cobertura
incompleta cuando existe el completo. Se comprueba en los tres planos:

1. `ARTEFACTOS_DE_EJE["capacidad_solo_tejido"] == "eje-capacidad-v95.json"`.
2. El artefacto declara `n == 140`.
3. El artefacto cita **los dos** bancos ciegos y cada uno con su **sello** (R72).

**No impide recablear un eje a otro banco** con su ADR. La regla solo exige que, si el banco está
sellado y entero en disco, se cobre la lectura entera.

**No redistribuye pesos** (R121) y **no des-retira** los ejes con `efecto real (negativo)`: la
coherencia sigue aportando 0 porque su control dice que la señal va en contra, y eso no es un
problema de cobertura.

## 5 · El control, y cómo se probó

`scripts/check-rules.py::_cota_inferior_del_eje()` —el nombre de la bandera se conserva para no tocar
el paso 145 de la puerta— es el paso que hace que R167 **gobierne** en vez de solo existir.

**Se probó en el sentido que importa:** apuntando la fórmula otra vez a `eje-capacidad-v87.json`:

```
  x regla 167: el eje no se cobra con la cobertura del banco entero
      la formula lee 'eje-capacidad-v87.json' para el eje de capacidad y R167 exige el
      artefacto que cubre el banco sellado entero (eje-capacidad-v95.json)
```

Y revirtiendo, verde. **Un control que solo se prueba en verde no es un control.**

La regla es el **paso 145** de la puerta (`regla_con_hueco cota-inferior`). Los cuatro números
viajan juntos: **145 / 140 / 138 / 133**.

## 6 · Los cuatro ejes, con la regla aplicada

| eje | peso | nivel | aporta | resolución | ¿medible? | estado |
| --- | ---: | ---: | ---: | ---: | :---: | --- |
| capacidad | 0,06 | 0,5000 | **0,0300** | 0,0455 | no | **cobra el banco entero** (R167) |
| cobertura | 0,04 | 0,6714 | 0,0000 | — | no | retirado por su control (R121) |
| coherencia | 0,03 | 0,0000 | 0,0000 | — | no | retirado por su control (R121) |
| versatilidad | 0,02 | 0,0000 | 0,0000 | 0,2000 | sí | mide cero |
| | **0,15** | | **0,0300** | | | |

Y la suma de pasos mínimos, que **baja** respecto de la ronda 94 (0,7750 → 0,6727) porque la rejilla
del eje de capacidad se hizo más fina (0,1250 → 0,0455):

$$\sum \text{pasos mínimos} = 0{,}6727 \;<\; 2{,}00 = R38 \qquad \Rightarrow \qquad 2{,}97 \text{ pasos por eje}$$

## 7 · Lo que este ADR deja dicho

1. **Un banco sellado leído a medias no es un banco distinto.** La lección de la ronda 78 protege
   contra cambiar de banco; no autoriza a cobrar la cifra de una parte del banco que ya está entero
   en disco.
2. **+0,75 puntos y el tejido sigue sin ganar.** Empata 11-11 y pierde en las 7 categorías, entre
   −0,0466 y −0,1162. La cifra sube porque la medición es completa, no porque el sistema mejore.
   **Publicar la subida sin esa frase sería el error que este ADR comete una vez y documenta dos.**
3. **El borrador equivocado se conserva escrito** (§2): la primera versión de R167 cobraba el mínimo
   y habría dejado 68,52. Un ADR que solo cuenta el acierto no enseña dónde estaba la trampa.
4. **Un cuello declarado hay que pagarlo para saber si era cierto.** Costó 0 generaciones y la
   declaración era falsa: lo que se ahorra no es solo el presupuesto, es una ronda entera midiendo
   el cuello equivocado.

## 8 · El comando

```bash
python scripts/resolucion-ejes-v95.py                  # los cuatro ejes y su resolucion
python scripts/check-rules.py --solo-cota-inferior     # R167
python scripts/compute-capacity.py                     # cobra 0,5000 -> capacidad 69.27
```
