# Desacuerdo entre el prompt 95 y el árbol

> Protocolo del prompt 95, encabezado: *«Si una cifra de este prompt no cuadra con el árbol,
> gana el árbol: se para y se documenta el desacuerdo en `docs/operations/desacuerdo-p95.md`
> antes de tocar una sola línea.»*
>
> **Este documento se escribe antes de tocar una sola línea.** Fecha: **2026-11-13**. Base:
> `v4.3.12` (`d3b30ab`), árbol limpio, capacidad **68,52**.

## 0 · Resumen

**Un solo desacuerdo, con tres consecuencias aritméticas.** El prompt 95 asigna a
`capacidad_solo_tejido` un **peso 0,03**; el árbol le da **0,06**. El árbol gana, y con él se
mueven tres cifras del prompt —margen, Σ pasos mínimos y la banda de la ruta B—. **La conclusión
de la ronda no cambia** (R38 sigue sin pagarse), pero **la aritmética del prompt sí**, y por eso
se publica.

**Los tres hechos (§0 del prompt) se confirman los tres, con su comando.** No hay desacuerdo en
H1, H2 ni H3. La tabla está en §2.

## 1 · El desacuerdo

| qué | el prompt dice | el árbol dice | fuente del árbol |
| --- | ---: | ---: | --- |
| peso de `capacidad_solo_tejido` | **0,03** | **0,06** | `scripts/compute-capacity.py:217` → `"capacidad_solo_tejido": 0.06,` |
| su margen | **1,8750** | **3,7500** | `compute-capacity.py --json` → `margen: 3.75` |
| Σ pasos mínimos de los ejes | **0,7750** | **1,1500** | aritmética de §1.2 |
| la ruta B, `estado 0,60` | **+0,675** | **+1,350** | aritmética de §1.3 |

### 1.1 · De dónde viene el error

**No es del prompt: es del documento que el prompt cita.** `docs/operations/resolucion-ejes-v94.md`
se contradice a sí mismo:

| dónde | qué dice | ¿cuadra? |
| --- | --- | :---: |
| §2, prosa | «El eje de capacidad tiene **3,75 puntos de margen**» | **sí** (peso 0,06) |
| §3, tabla | `capacidad` · peso **0,03** · paso **0,3750** | **no** (esa columna exige peso 0,06) |

La tabla de §3 se escribió con el peso de una versión anterior del ítem y la prosa con el vigente.
El prompt 95 copió **la tabla** (§2.3, §4.2) y heredó el número viejo. **La lección de la ronda 94
otra vez, en un documento distinto:** un control que existe y no gobierna.

**Comando que lo cierra:**

```bash
.venv/Scripts/python.exe -c "import subprocess,json; d=json.loads(subprocess.run(['.venv/Scripts/python.exe','scripts/compute-capacity.py','--json'],capture_output=True,text=True).stdout); it={x['clave']:x for x in d['items']}; print(it['capacidad_solo_tejido']['peso'], it['capacidad_solo_tejido']['margen'])"
# imprime: 0.06 3.75
```

### 1.2 · Consecuencia 1 · Σ pasos mínimos

El «paso mínimo» de un eje es `resolución × peso × 100` (así lo hace `resolucion-ejes-v94.md` §3:
`0,1250 × 0,03 × 100 = 0,3750`). Con el peso real:

| eje | peso | resolución | paso en puntos (árbol) | paso (prompt) |
| --- | ---: | ---: | ---: | ---: |
| capacidad | **0,06** | 0,1250 | **0,7500** | 0,3750 |
| cobertura | 0,04 | retirado | 0,0000 | 0,0000 |
| coherencia | 0,03 | retirado | 0,0000 | 0,0000 |
| versatilidad | 0,02 | 0,2000 | 0,4000 | 0,4000 |
| | | **Σ** | **1,1500** | 0,7750 |

$$\sum \text{pasos mínimos} = 1{,}1500 \;<\; 2{,}00 = R38$$

**La conclusión del prompt sobrevive** —un paso mínimo en cada eje no paga un minor, y dos
tampoco (2,30 ≥ 2,00: **dos pasos en cada eje sí lo pagarían**, 2,30)—, pero la frase «ni dos pasos
en cada uno» del prompt 95 §2.4 pasa a ser **falsa con el peso real**: dos pasos dan **2,30** y
**sí** cruzan R38. Se publica la corrección.

### 1.3 · Consecuencia 2 · la ruta B mueve el doble

La fórmula del prompt §4.2 es:

$$\Delta = (\text{estado}_{140} - 0{,}3750) \times \underbrace{0{,}03}_{\text{prompt}} \times 100$$

con el peso del árbol:

$$\Delta = (\text{estado}_{140} - 0{,}3750) \times \underbrace{0{,}06}_{\text{árbol}} \times 100$$

| estado del eje medido sobre 140 tareas | Δ (prompt) | **Δ (árbol)** |
| ---: | ---: | ---: |
| 0,80 | +0,675 | **+1,350** |
| 0,60 | +0,675 | **+1,350** |
| 0,3750 (sin cambio) | 0,000 | **0,000** |
| 0,30 | −0,225 | **−0,450** |

**Es de dos filos y el filo negativo pesa el doble de lo que el prompt decía.**

### 1.4 · Consecuencia 3 · la suma honesta

El prompt §0.2 y §4.3 publican **70,90** como techo de las tres rutas de software. Con el peso real:

$$68{,}52 + \underbrace{1{,}215}_{\text{formato}} + \underbrace{1{,}350}_{\text{eje al 0,60}} + \underbrace{0{,}286}_{\text{etiqueta}} + \underbrace{0{,}200}_{\text{nota}} = \mathbf{71{,}571}$$

$$\text{faltan} \; 70{,}92 - 71{,}571 = -0{,}651 \;\Rightarrow\; \textbf{el mejor caso SÍ cruza, con +0,65 de margen}$$

**Cambia el titular de la ronda, no la decisión.** El prompt abría con «faltan 0,04 incluso en el
mejor caso»; con el peso real **el mejor caso cruza**. Pero sigue siendo un **techo**, no una
previsión: exige las cuatro rutas en su borde superior simultáneamente, y el eje con `estado
0,60` **no está medido**. El escenario realista (**69,5 – 70,2**) no se mueve.

> **Lo que se dice al abrir, corregido:** la ronda tiene **una** configuración aritmética que cruza
> 70,92 —las cuatro rutas en su techo, con el eje subiendo a 0,60— y **ninguna** de las cuatro
> está garantizada. El escenario realista sigue siendo **69,5 – 70,2 y sin minor**.

## 2 · Lo que sí cuadra (los tres hechos, con su comando)

| hecho | el prompt dice | el árbol dice | ¿cuadra? |
| --- | --- | --- | :---: |
| **H1** · cuota de `codigo`+`depuracion` | 73,7 % | **73,66 %** (`0.7366`) | **sí** |
| **H1** · total de tokens | 5 521,6 | **5 521,0** (140 × 39,4357) | **sí** (redondeo) |
| **H1** · `matematicas` | 0,7122 con 14,20 tok | **0,7122 / 14,20** | **sí** |
| **H1** · `depuracion` | 0,6415 con 112,00 tok | **0,6415 / 112,00** | **sí** |
| **H1** · ratio de nota por token | 8,8× | **8,76×** | **sí** |
| **H2** · declarado / ejecutado | 438 / 208 | **438 / 208** (`traspaso-p94.md:70`) | **sí** |
| **H2** · «está gastado» | literal | **literal** (`resolucion-ejes-v94.md:77`) | **sí** |
| **H3** · fórmula efectiva | `(0,6056 + 0,4108)/2 = 0,5082` | **0,5082** | **sí** |
| **H3** · `creatividad` | techo 0,6000 · 0 correctas | **0.6 / 0** | **sí** |
| **H3** · `depuracion` | techo 0,6000 · 0 correctas | **0.6 / 0** | **sí** |
| **H3** · la contradicción | cubierta con 8 correctas | **`acierto 0.4`, `correctas 8`** en `por_categoria` | **sí, y es contradicción** |
| §2.1 · puerta | 141 / 136 / 134 / 129 | **141** / 136 / 134 / 129 | **sí** |
| §2.1 · tests y docs | 1420 / 937 / 868 / 197 | **1420 / 937 / 868 / 197** | **sí** |
| §2.1 · última regla | R162 | **R162** | **sí** |
| §2.1 · backlog | 8 de 15 | **8** | **sí** |
| §2.5 · techo y margen bruto | 31,48 / 31,48 | **31,48 / 31,4835** | **sí** |
| §2.5 · margen alcanzable | 21,15 | **21,1502** | **sí** |

**La contradicción de `depuracion` es real y la ronda la hereda como H3:** el mismo artefacto
publica `acierto 0,40` (8 correctas de 20) y un techo de **0 correctas respondiendo la
referencia**. Una de las dos cifras es falsa. **T19 la diagnostica.**

## 3 · Qué se hace con el desacuerdo

1. **Gana el árbol.** Todos los cálculos de la ronda usan **peso 0,06** y **margen 3,7500**.
2. **`docs/operations/resolucion-ejes-v94.md` no se reescribe** (documento fechado, R123): se
   anota la errata **al lado**, en `resolucion-ejes-v95.md` (T64), con `superado_por`.
3. **§2.4 y §4.3 del prompt 95 quedan superados por §1.2 y §1.4 de este documento.**
4. **No se para la ronda.** El desacuerdo es una **errata de transcripción con consecuencia
   aritmética**, no una base falsa: la capacidad, la versión, la puerta y los tres hechos cuadran.
   El protocolo manda parar cuando una cifra del prompt no cuadra con el árbol; se ha parado, se
   ha documentado aquí, y **se sigue con el número del árbol**.

## 4 · Las cifras del prompt que se sustituyen

| dónde | cifra del prompt | cifra vigente | motivo |
| --- | ---: | ---: | --- |
| §2.3 · peso de `capacidad_solo_tejido` | 0,03 | **0,06** | `compute-capacity.py:217` |
| §2.3 · margen de `capacidad_solo_tejido` | 1,8750 | **3,7500** | `(1 − 0,375) × 0,06 × 100` |
| §2.4 · Σ pasos mínimos | 0,7750 | **1,1500** | §1.2 |
| §2.4 · «ni dos pasos en cada uno» | no lo pagarían (1,55) | **sí lo pagarían (2,30)** | §1.2 |
| §4.2 · ruta B | ±0,675 | **±1,350** | §1.3 |
| §0.2 · suma honesta | 70,90 | **71,571** | §1.4 |
| §0.2 · «faltan 0,04» | faltan 0,04 | **sobran 0,651 en el techo** | §1.4 |
