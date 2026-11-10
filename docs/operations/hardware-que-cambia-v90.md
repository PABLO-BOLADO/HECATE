# Qué cambia exactamente al comprar, y qué no (v90 · T70)

> **Artefacto de T70.** La decisión de T69 es **esperar** (la condición A del ADR 0061 está en 2 de 4).
> Este documento concreta **qué ítems se moverían si el titular invocara la condición B**, cuánto, y
> —lo que importa más— **qué no cambia** aunque las placas lleguen y funcionen.

## 1 · Lo que se mueve, ítem por ítem

| ítem | peso | hoy | con las dos placas documentadas | Δ aportación |
| --- | ---: | ---: | ---: | ---: |
| `nodos_fisicos` | 0,05 | 0,333 | **1,000** | **+3,33 puntos** |
| `capacidad_solo_tejido` | 0,06 | 0,375 | **sin cambio medido** | 0 |
| `latencia_p50` | 0,06 | 0,500 | **sin cambio** | 0 |
| `supervivencia_al_fallo` | 0,05 | 0,833 | **sin cambio** | 0 |

**Sólo un ítem se mueve, y su peso es 0,05.** Que el efecto sea de +3,33 puntos no viene del peso, sino
de que el ítem está en **0,333** y su meta son 3 nodos: pasar de 1 a 3 lo lleva al techo.

## 2 · El cálculo, sin adornos

```
hoy:                     nodos_fisicos() = 1  ->  1 / 3 = 0,3333  ->  0,05 x 0,3333 = 0,01667
con dos placas:          nodos_fisicos() = 3  ->  3 / 3 = 1,0000  ->  0,05 x 1,0000 = 0,05000
diferencia:              0,05 x (1 - 0,3333) x 100 = +3,33 puntos de capacidad
```

Y `nodos_fisicos()` cuenta una placa **sólo si** su documento de operaciones guarda la salida literal
de `uname -a`, con el patrón `Linux <host> <kernel> ... (aarch64|x86_64)`. Un documento que dice
«pendiente» **no cuenta** (R15): dar por medido lo que no se midió es lo que prohíbe la regla.

## 3 · Lo que **no** cambia, y hay que decirlo antes de gastar

| qué | por qué no cambia |
| --- | --- |
| **la latencia** | la placa no está en el camino de la petición: el servidor sigue siendo el mismo `llama-server` local. `latencia_p50` seguiría en 0,500 |
| **los tokens** | se generan en el mismo motor, con el mismo prompt. `tokens_por_tarea` seguiría en 0,743 |
| **la coherencia** | sigue retirada por su control; ninguna placa la resucita |
| **la versatilidad** | exige ganar categorías por nota, y una placa no cambia ninguna nota |
| **`tareas_compuestas_resueltas`** | exige re-correr el banco compuesto, que son generaciones, no hardware |
| **R38** | 69,85 + 3,33 = **73,18** es aritmética, no una medición |
| **las 21 etiquetas humanas** | las pone una persona, no una placa (R125) |

**El hardware mueve un ítem de veinticinco.** No es la palanca que cambia el sistema: es la palanca que
cambia **uno de los cuatro** bloqueos grandes, y el único que se resuelve con dinero en vez de con
trabajo.

## 4 · Los otros tres bloqueos grandes, para comparar

| bloqueo | margen | se resuelve con | cuesta |
| --- | ---: | --- | --- |
| `latencia_p50` | **+3,00** | medir el motor y bajar el `p50` de 9 717 a 1 430 ms | trabajo, y **no se sabe si es posible** |
| `capacidad_solo_tejido` | **+3,75** | ablación + ADR del método de composición | trabajo, sin generaciones |
| `tareas_compuestas_resueltas` | **+3,88** | re-correr 4 bancos compuestos | **generaciones** |
| **`nodos_fisicos`** | **+3,33** | dos placas documentadas | **~$360** |

Los cuatro valen entre +3,00 y +3,88: **ninguno es más barato que otro en puntos**, y el de hardware es
el único con precio conocido. Los otros tres tienen incertidumbre; este tiene factura.

## 5 · El orden que menos dinero arriesga

1. **`V90-2`** (+0,750): ablación del método de composición de `capacidad_solo_tejido`. Cuesta **$0** y
   ya está medido el punto de partida.
2. **`V90-1`** (−0,154): recablear `calidad_del_banco` al instrumento vigente. Cuesta **$0** y **baja**
   la cifra; se hace por honestidad, no por puntos.
3. **las dos placas** (+3,33): $360, y sólo cuentan cuando su `uname -a` esté documentado **y** la
   condición A del ADR 0061 lo permita.

**El orden no es el de puntos, es el de riesgo.** Lo que cuesta $0 se hace primero aunque dé menos,
porque no se puede perder. Y el paso 3 no está desbloqueado: los dos primeros sí.

## 6 · Lo que este documento no afirma

- **No afirma** que la compra esté autorizada. La recomendación de T69 es **esperar**: la condición A
  del ADR 0061 exige cuatro cosas a la vez y hay dos. Esto es la aritmética de lo que pasaría por la
  vía B, no una autorización.
- **No afirma** que la tercera medida sea trivial. `nodos_fisicos()` cuenta **esta máquina + una placa
  por documento**; con dos placas documentadas llega a 3. Con **una** sólo llega a 2 (estado 0,667,
  +1,67).
- **No afirma** que ARM64 compile. La ruta cruzada sigue bloqueada en `ring`.
- **No promete** que la placa sirva para inferir con un modelo de 3B: la Radxa no, por RAM.

## 7 · Reproducirlo

```bash
# el ítem, con su fuente
.venv/Scripts/python.exe -c "
import json,sys; sys.path.insert(0,'scripts')
import importlib.util as u
s=u.spec_from_file_location('c','scripts/compute-capacity.py'); m=u.module_from_spec(s); s.loader.exec_module(m)
print('nodos_fisicos() =', m.nodos_fisicos(), 'de', m.NODOS_OBJETIVO)"
```
