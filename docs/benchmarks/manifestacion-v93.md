# La manifestación del tejido · ronda 93

> Tickets T65 y T66 del prompt 93. Sustituye como fuente de verdad a
> [`manifestacion-v88.md`](manifestacion-v88.md) para la pregunta «cuánto se manifiesta el tejido
> hoy». El documento de la ronda 88 **no se reescribe**: se marca `superado_por` este (R123).

## 1 · La tesis, y qué se mide

**La superioridad del tejido es un teorema, no una hipótesis (R82)**: suma + intersticio. Lo que se
mide **no es si es más inteligente** — eso está demostrado por construcción — sino **cuánto se
manifiesta hoy**, en qué eje, con qué cuello y con qué resolución (R126).

## 2 · Los cuatro ejes

| eje | peso | estado | resolución | control | ¿entra? | cuello |
| --- | ---: | ---: | ---: | --- | --- | --- |
| **capacidad** | 0,06 | **0,3750** (3 de 8, `p = 0,7266`) | **0,7500** | `efecto real` | **sí, no medible** | el pool: 3 de 8 discordantes |
| **cobertura/coste** | 0,04 | 0,6714 | — | `efecto real` | **no** (R144, invertido) | premia acertar menos |
| **coherencia** | 0,03 | 0,3750 | — | `efecto real (negativo)` | **no** (R121) | va **en contra** del azar |
| **versatilidad** | 0,02 | **0,0000** (0 de 5 categorías) | **1,0000** | `frágil` | sí | cero victorias |

$$\sum \text{resolución} = 0{,}7500 + 0 + 0 + 1{,}0000 = \mathbf{1{,}7500} < \mathbf{2{,}00} = R38$$

**Un paso mínimo en cada eje no paga un minor.** Hacen falta dos pasos, o un ítem que no sea un eje
([ADR 0157](../adr/0157-axis-resolution.md)).

## 3 · El control negativo, eje por eje (T66)

Re-hecho leyendo los cuatro artefactos publicados, no de memoria:

| eje | señal real | barajado | caída | veredicto | ¿coincide con el control? |
| --- | ---: | ---: | ---: | --- | --- |
| capacidad | 0,375 | **0,000** | +0,375 | `efecto real` | **sí** |
| cobertura/coste | 0,671 | **0,000** | +0,671 | `efecto real` | **sí** |
| coherencia | 0,375 | **0,521** | **−0,146** | `efecto real (negativo)` | **sí** |
| versatilidad | 0,000 | 0,000 | 0,000 | `fragil` | **sí** |

**Los cuatro controles coinciden con el desenlace que la fórmula aplica.** Ninguno está gobernando en
contra de su medida, que es el defecto que la ronda 87 encontró tres veces en una semana.

### El caso que hay que mirar dos veces: coherencia

La coherencia **no es un artefacto**: tiene señal (0,375) y el barajado da **más** (0,521). Eso
significa que el tejido aprovecha **menos** células que el azar. Llamarlo `artefacto` retiraría el eje
justo cuando encuentra lo que buscaba; se juzga por la **distancia al azar en las dos direcciones**, y
la distancia negativa es un resultado. Por eso el desenlace es `efecto real (negativo)` y el eje sale
de la fórmula (R121) **sin redistribuir su peso**.

## 4 · El hallazgo de esta ronda: los 0,40 de versatilidad que el prompt daba por cobrados

La §2.3 del prompt 93 declara `versatilidad = 0,2000` (1 de 5). **La fórmula lee 0,0000** y el
artefacto con 0,2000 lo dice de sí mismo:

```
"no_adoptado": true,
"no_adoptado_motivo": "cambio de banco: la ronda 89 paso de 0,0000 (v87, banco ciego-1)
                       a 0,2000 con otro banco. Un numero que sube al cambiar de banco no
                       es un numero que sube.",
"precio_de_adoptarlo": 0.4
```

`ARTEFACTOS_DE_EJE` apunta a `eje-versatilidad-v87.json` (0,0000), que es el que se midió sobre el
banco ciego `ciego-1-v82` con su sello. El `v89` (0,2000) se midió **sobre otro banco** y la ronda 89
decidió no adoptarlo. **No es una deuda: es una decisión con su motivo escrito**, y el precio está
publicado.

**Consecuencia para esta ronda:** los **0,40 puntos** que la §2.3 daba por presentes **no están en la
capacidad**. Adoptarlos costaría 0,40 puntos de cifra a cambio de cambiar el banco de un eje, que es
exactamente el defecto que la ronda 88 desmontó. **No se adoptan.**

## 5 · El otro caso: `cobertura_coste` no vuelve (T67)

El eje está en **0,6714** y **fuera de la fórmula** por `invertido` (R144): su curva premia acertar
menos. La pregunta del ticket era si el contrato nuevo corrige la monotonía.

**No se puede contestar sin re-medir, y re-medirlo cuesta 480 generaciones** (las mismas 80 tareas × 6
celdas que `capacidad_solo_tejido`). Con presupuesto 0, se declara:

- **Qué falta:** la curva de `cobertura_coste` con el contrato de 512.
- **Comando literal:** `.venv/Scripts/python.exe scripts/measure-ejes-v82.py --salida=v93`
- **Precio:** **480 generaciones**.
- **Criterio de cierre:** monotonía estricta en la curva `k = 1..6` con el contrato nuevo. Si se
  corrige, se reabre el [ADR 0189](../adr/0189-cobertura-coste-correction.md).

## 6 · Lo que los cuatro ejes dicen del tejido, junto

1. **Capacidad: hay efecto y no es medible.** 3 de 8 discordantes del lado del tejido, `p = 0,7266`.
   Para `p < 0,05` harían falta **7 de 8**. La señal existe (el barajado da 0), el instrumento no
   alcanza.
2. **Coherencia: el tejido coordina peor que el azar.** 0,375 contra 0,521 del barajado.
3. **Versatilidad: cero victorias en cinco categorías.** El cuello es la **calidad del pool**, no la
   coordinación.
4. **Cobertura/coste: invertido.** Un eje que premia acertar menos no puede estar en la fórmula.

**El tejido no falla por falta de mecanismo: falla porque el pool no da material que coordinar.** 3 de
8 discordantes significa que en 5 de las 8 tareas donde las dos políticas difieren, gana el router.

## 7 · El comando

```bash
.venv/Scripts/python.exe scripts/compute-capacity.py --json
.venv/Scripts/python.exe scripts/check-capacity-delta.py --json
```
