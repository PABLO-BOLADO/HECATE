# La recomendación de hardware, sola y sin contexto (v90 · T72)

> **Artefacto de T72.** T69 decidió, T70 dijo qué cambia y T71 cuánto cuesta. Este documento es la
> recomendación **en una página**, para que se pueda citar sin arrastrar las otras tres.

## **Esperar. No comprar todavía — y no por prudencia, por la condición que el propio ADR exige.**

| | |
| --- | --- |
| **qué** | nada, este release. La compra queda a la espera de la condición A |
| **por qué** | la condición A del [ADR 0061](../adr/0061-hardware-deferred.md) exige **cuatro** cosas a la vez y hay **dos** |
| **la que falta de largo** | capacidad **62,94 %** con los umbrales de `v4.1.0`, frente a **80 %**. Está **1,80 puntos más lejos** que cuando se escribió el ADR (64,74 %) |
| **la otra que falta** | motor con **8 de 14** mejoras medidas, frente a 14 |
| **qué se cumplió** | `interfaces_de_primera` **1,000** (pedía 0,60) y cascada **20,8 tok / 0,6002** (pedía ≤ 25,0 con nota ≥ 0,60) |
| **qué se mediría al comprar** | `nodos_fisicos` de 1 de 3 a **3 de 3** = **+3,33 puntos** (69,85 → 73,18 en aritmética) |
| **cuánto costaría** | **~$360** |
| **qué no mueve** | latencia, tokens, coherencia, versatilidad, ni el banco compuesto |
| **la única puerta abierta** | la **condición B**, que es una decisión del titular y no del código |

## Las tres cosas que hacen que `esperar` no sea una excusa

1. **La cuenta está hecha y es buena.** ~$360 por **+3,33 puntos** es el mejor retorno por dólar del
   backlog abierto, y es el único bloqueo grande con factura conocida en vez de trabajo incierto. Si
   estuviera permitido, sería la compra obvia.
2. **El escenario malo es inocuo.** Si las placas no arrancan o no se documentan, el ítem se queda en
   0,333 igual que hoy. Lo único perdido son los $360, y eso está dicho antes de gastarlos.
3. **El ADR 0061 se enmienda, no se rodea.** Su §«Consecuencias» dice: *«El día que se cumpla la
   condición A, este ADR se enmienda, no se borra.»* Comprar antes escribe un ADR nuevo que contradice
   el que gobierna — exactamente lo que esta ronda prohíbe hacer con los umbrales.

## Las tres cosas que no se deben creer

1. **Que el overhead medido desbloquea la compra.** `overhead_hecate_ms` = **35,94 ms** sobre una
   inferencia de **324 ms** (el 11 %) es un dato nuevo y bueno, y **no es una de las cuatro condiciones
   de A**. La primera versión de este documento lo presentaba como «la condición que la aplazaba» y
   marcaba cuatro de cinco cumplidas: **las cinco no existían**. El ADR tiene cuatro en A y una B.
2. **Que comprar da los +3,33.** Dan +3,33 **cuando las dos placas estén documentadas** con su
   `uname -a` literal. Comprar y no documentar deja el ítem exactamente igual.
3. **Que 73,18 es una medición.** Es aritmética sobre un estado que hoy vale 0,333. La medición es el
   `uname -a`, y no existe todavía.

## Si el titular invoca la condición B

El ADR 0061 la define así: *«Decisión explícita del usuario. Es un acto suyo, no del código. Si la
pide, se hace, y entonces se declara en el ADR correspondiente que el hardware entró por decisión y no
por criterio técnico.»*

Entonces sí, y en este orden:

| orden | qué | puntos | coste | por qué en ese orden |
| ---: | --- | ---: | ---: | --- |
| 1 | `V90-2` · ablación del método de composición | **+0,750** | **$0** | el punto de partida ya está medido; sólo falta la ablación |
| 2 | `V90-1` · recablear `calidad_del_banco` | **−0,154** | **$0** | baja la cifra y se hace igual: es honestidad, no puntos |
| 3 | la compra del par | **+3,33** | **$360** | el único con factura y el único que cierra `C3` y `C4` |

El orden es **de riesgo creciente**, no de puntos decrecientes: lo que cuesta $0 no se puede perder.

Y la frase que habría que escribir en el ADR de entrada es, literalmente, la del 0061: *«la placa entra
por decisión del titular, no porque el software esté listo»*.

## La frase, si sólo se lee una

> **Esperar. ~$360 comprarían +3,33 puntos y cerrarían `C3` y `C4`, pero la condición A del ADR 0061
> —cuatro partes a la vez— está en 2 de 4, y la que falta de largo es la capacidad: 62,94 % frente a
> 80 %, hoy más lejos que cuando se escribió el ADR. El overhead de 35,94 ms es un dato bueno y no es
> una de esas cuatro condiciones. La compra sólo entra por la condición B, que decide el titular.**

## Lo que esta página no repite

Los detalles están en sus tres artefactos, y cada uno tiene su tabla:

- la decisión y las **cuatro** condiciones de A más la B → [`hardware-decision-v90.md`](hardware-decision-v90.md)
- qué ítems se mueven y cuáles no → [`hardware-que-cambia-v90.md`](hardware-que-cambia-v90.md)
- el desglose del dinero y el coste de no comprar → [`hardware-coste-v90.md`](hardware-coste-v90.md)

**No se reescribe ninguno de los tres aquí**: esta página los cita, que es lo que R123 pide (un
concepto, una cifra, en un sitio).
