# ADR 0061 · El hardware se aparca por política, no por falta de acceso

- **Fecha:** 2026-11-04
- **Estado:** Aceptado
- **Sustituye a:** la Regla 35 («usar el hardware disponible»), que queda suspendida
- **Relacionado:** [0054](0054-route-c-nature-changed.md), [0057](0057-route-d.md), [0058](0058-release-v402.md)

## Contexto

La Regla 35 decía «si hay hardware disponible, se usa». El Jetson Orin está en casa y `C3`/`C4` llevan
varios releases en el backlog como «bloqueado por entorno». Eso es una lectura falsa: **no falta
acceso, sobra software sin optimizar**.

Los números que hacen insostenible la lectura anterior:

| hecho | cifra | consecuencia |
| --- | --- | --- |
| `p50` de extremo a extremo | **2 859 ms** | no es una API web; no hay desglose por capa |
| overhead propio del organismo | **no medido** | no se sabe cuánto de esos 2 859 ms es HECATE y cuánto el modelo |
| transportes ciudadanos | **2 de 5** | WiFi, Bluetooth y móvil no existen como interfaz |
| mejoras del motor con delta | **0 de 14** | ningún cambio con `medido_antes → medido_despues` |
| capacidad | **62,57 %** | de los 64,57 % que se exigen para el siguiente release |

Mover este software a un Orin ahora **traslada el cuello de botella**, no lo resuelve: se tendría el
mismo overhead sobre una CPU más rápida, y las mediciones de velocidad seguirían sin desglose, así que
la mejora sería atribuible a la placa y no al producto. Además introduciría una variable nueva
(núcleos distintos, ARM64, memoria compartida con GPU) en medio de la única serie de mediciones que hoy
es comparable consigo misma.

## Decisión

**`C3`, `C4`, el Jetson y la segunda laptop no se tocan en esta ronda.** Permanecen en
`docs/operations/backlog.md` con estado `bloqueado_decisión` y `deadline: "cuando A o B"`.

Se reabre el hardware cuando se cumpla **una** de las dos condiciones:

### Condición A · la del producto

Las cuatro a la vez:

1. **capacidad ≥ 80 %** (hoy 64,74 % con los umbrales de `v4.1.0`);
2. **motor con 14 mejoras medidas** con `delta > 0` (hoy 8 de 14: cuatro revertidas por no mover la aguja y dos que no arrancan);
3. **los 4 transportes implementados y probados**, con `interfaces_de_primera ≥ 0,60` (hoy 0,40);
4. **cascada en su frontera medida: ≤ 25,0 tokens con nota ≥ 0,60** (hoy 20,8 tokens con 0,6002).

> **Condición 4 reformulada el 2026-11-05.** Pedía «cascada ≤ 15 tokens sin bajar de nota 0,599», que
> es **imposible por construcción**: `coste_de_la_cascada` suma todos los intentos, así que verificar
> una sola tarea ya paga dos generaciones y el mínimo medido es 20,8 tokens. Una condición que el
> software no puede cumplir **nunca** desbloquea el hardware, y una cerradura que no abre no es una
> cerradura: es una excusa. El número nuevo sale del
> [ADR 0066](0066-thresholds-renegotiated.md) §3.4, con su cociente y su margen.

El sentido de la condición A es que el hardware **solo se compra cuando el software ya no da más de
sí**. Con las cuatro cumplidas, la pregunta «¿y en un Orin?» tiene una respuesta interesante: cuánto
añade la placa a un sistema ya optimizado. Antes de eso, la respuesta sería «añade lo que añada
cualquier CPU más rápida a cualquier programa sin optimizar», que no es una medición del producto.

**Lo que la condición A ya no exige, y por qué:** ningún umbral que el [ADR 0066](0066-thresholds-renegotiated.md)
haya declarado imposible en este rig. Exigir `e2e_100 < 800 ms` (11,69× el techo) o `I(2)−I(1) > 0,05`
(0,43× lo medido) para comprar una placa sería el mismo error con otra cifra.

### Condición B · la del titular

**Decisión explícita del usuario.** Es un acto suyo, no del código. Si la pide, se hace, y entonces se
declara en el ADR correspondiente que el hardware entró por decisión y no por criterio técnico, con la
frase exacta: *«la placa entra por decisión del titular, no porque el software esté listo»*.

## Alternativas consideradas y descartadas

| alternativa | por qué no |
| --- | --- |
| **Usar el Jetson ya, como secundario** | Introduce ARM64 y otra CPU en la serie de mediciones. El `RTO` de 2 471,8 ms ya era ambiguo en **un** equipo; con dos placas distintas deja de ser comparable |
| **Formatear el Jetson y no medir con él** | Un nodo que no se mide es un nodo que no cuenta (R15). Gastaría una sesión y no movería ningún ítem |
| **Medir «cuánto daría» por extrapolación de GFLOPS** | Es exactamente la simulación que la Regla 10 prohíbe. La vía B se falsó así: la predicción decía 23 % y la medición dio −4,7 % |
| **Dejar `C3`/`C4` como «bloqueado por entorno»** | Es falso y el repositorio lo sabe: el binario ARM64 ya existe (ADR 0054, `e_machine = 0xb7`). Decir «bloqueado» cuando es «aparcado» es una excusa, y las excusas no se auditan |

## Verificación

1. `scripts/check-rules.py` falla si un ticket de `v4.1.0` o `v4.2.0` ejecuta `ssh`, `scp`, `rsync`
   contra una placa, o instala por primera vez un toolchain `aarch64-linux-gnu`.
2. `docs/operations/backlog.md` tiene `C3` y `C4` en `bloqueado_decisión` con la fecha de revisión de
   la condición.
3. El paso 24 de `verify.sh` sigue exigiendo dueño, fecha y criterio de cierre a los abiertos, así que
   un `bloqueado_decisión` sin condiciones rompe la puerta.

## Consecuencias

- `nodos_fisicos` se queda en **0,333 (1 de 3)** y ese ítem vale 0,10 de capacidad. Es una decisión
  consciente: se renuncia a 0,067 puntos de capacidad ahora para no contaminar la serie.
- La disponibilidad real (`RTO`, `MTTR`, pérdida) sigue midiéndose **en un solo equipo**, y eso se
  declara en cada documento que la cite. `D3` puede cerrar 3 de sus 5 escenarios en un equipo (los dos
  de caída y la pérdida); los dos que exigen dos placas se quedan declarados como no medidos.
- El día que se cumpla la condición A, este ADR se enmienda, no se borra.
