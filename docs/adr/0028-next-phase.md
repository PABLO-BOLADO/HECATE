# ADR 0028 · La próxima fase: el órgano que falta es medir la calidad por tarea

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **cobertura de +17 tareas** (12,1 %). Con el juez nuevo son **+3 tareas (2,1 %)**; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/adr/0028-next-phase.md`


- **Estado:** aceptado.
- **Fecha:** 2026-10-31
- **Fase:** prompt 51, posterior a `v3.5.1`
- **No revisa:** la ontología del [ADR 0026](0026-pluricellular-ontology.md), restaurada por el
  [ADR 0027](0027-category-error-and-restoration.md). La NCM sigue cerrada como compresor.

## Contexto

Tras el prompt 51 las cuatro propiedades emergentes quedan así:

| propiedad | resultado | veredicto |
| --- | --- | --- |
| **Cobertura** | unión 78 tareas vs mejor célula 61 → **+17** (12,1 %) | **demostrada** |
| **Redundancia** | 4 de 6 con ≤5 % de caída; **5 de 6 son esenciales** | **parcial, tope de capacidad** |
| **Célula débil** | `smollm2-135m` sigue sin aportar (0 tareas) | **no** |
| **Primer respondedor** | **23 respuestas finales**, 62 consultas | **demostrada** |
| **Especialización** | 15,0 % de producción · 35,0 % sin coste · **techo 37,5 %** | **no** |

Y las causas están medidas, no supuestas:

1. **El clasificador de requisitos era un defecto real y está reparado**: cobertura 65,0 % → **98,6 %**,
   exactitud 58,6 % → **97,9 %**.
2. **El techo de la especialización es 37,5 %** con un perfil de cuatro constantes por célula medidas
   con cinco pruebas. Con requisitos oráculo se llega a 37,5 % y ahí se para.
3. **La redundancia 6/6 exige capacidad**: cinco células resuelven tareas que ninguna otra resuelve.
4. **El hardware real está bloqueado por entorno**, no por código: sin toolchain ARM64, sin Docker, sin
   acceso a las placas.

## La decisión

**Opción A — continuar con el organismo hasta demostrar las cuatro propiedades.**

Se elige ésta. La razón no es inercia: es que el prompt 51 ha identificado **exactamente** qué falta y
cuánto cuesta, y ninguna de las dos cosas es una pieza de routing.

**Descartadas, y por qué:**

- **Opción B — pausar el organismo y consolidar hardware.** El bloqueo de hardware es de entorno: no se
  desbloquea escribiendo código, se desbloquea teniendo acceso a las placas. Pausar el desarrollo hasta
  que eso ocurra dejaría parado lo único que sí se puede avanzar aquí.
- **Opción C — pivotar a orquestador de LLMs.** Descartada por el ADR 0027, y con razón: la cobertura de
  +17 tareas es una propiedad que un orquestador no tiene.

## El siguiente órgano, y por qué no es routing

La especialización no puede pasar del 37,5 % porque la **calidad se estima por célula**, no por tarea:

```text
hoy:     perfil = {razonamiento: 0,40, codigo: 0,58, ...}   (constante por célula, 5 pruebas)
hace falta: calidad(célula, tarea) -> número               (una estimación por par)
```

Eso **no** es una séptima regla de reparto: es una fuente de datos que hoy no existe. El reparto ya sabe
qué hacer con una calidad por tarea; lo que no tiene es el dato. Confundir las dos cosas es lo que llevó
a construir tres routers que no mejoraban nada.

Las tres piezas que lo permitirían **ya están en el código y ninguna está conectada**:

| pieza | qué aporta | por qué no basta hoy |
| --- | --- | --- |
| `PeerReliability::registrar_calidad_con_prompt` | ya guarda la nota **por prompt** | no la consulta el reparto |
| `RouterSLM::plan_de_reparto` | planifica consciente de la confianza | no recibe el prompt |
| `DimensionPosteriors` | actualiza el perfil por dimensión | sigue siendo por célula, no por tarea |

El órgano nuevo es **conectar esas tres**, no añadir una cuarta.

## Condición de reapertura

Esta decisión se revisa si se cumple **cualquiera** de estas tres:

1. **La especialización supera el 37,5 %** de la línea base constante en el banco de 140 tareas. Eso
   significaría que el dato por tarea existe y funciona, y habría que volver a medir las cuatro
   propiedades: el organismo habría cambiado de régimen.
2. **Se añaden células que cubran las tareas exclusivas** de las cinco esenciales. Entonces la
   redundancia 6/6 pasa a ser alcanzable y hay que volver a medirla.
3. **Se desbloquea el hardware real** (ARM64, dos máquinas, o Docker). Las cifras de loopback dejarían de
   ser el techo de lo comprobable.

Y una condición de **cierre**, que es la que el ADR 0027 fijó y aquí se hereda: la ontología del
ADR 0026 se revierte sólo si fallan **las cuatro** propiedades y el fallo es robusto en **tres
configuraciones de células**. Hoy: una demostrada, dos parciales o demostradas por otra vía, una
fallida, en una configuración.

## Lo que este ADR NO afirma

- **No afirma que el organismo sea emergente en el sentido fuerte.** Una propiedad demostrada de cuatro
  no es una victoria; es un resultado parcial, y así está publicado.
- **No promete que conectar las tres piezas suba la especialización al 70 %.** Promete que es el único
  camino que queda y que hoy no está intentado.
- **No afirma que el hardware esté listo.** Está documentado como bloqueado, con tres rutas.

## Referencias

- [`docs/audit/routing-failure-analysis.md`](../audit/routing-failure-analysis.md) — la causa, con número
- [`docs/audit/redundancy-coverage.md`](../audit/redundancy-coverage.md) — 5 de 6 esenciales
- [`docs/benchmarks/emergence-four-metrics-v2.md`](../benchmarks/emergence-four-metrics-v2.md) — antes/después
- [`docs/architecture/cell-roles.md`](../architecture/cell-roles.md) — el rol de primer respondedor
- [`docs/operations/road-to-hardware.md`](../operations/road-to-hardware.md) — qué falta y cómo
- [ADR 0027](0027-category-error-and-restoration.md) · [ADR 0026](0026-pluricellular-ontology.md)
