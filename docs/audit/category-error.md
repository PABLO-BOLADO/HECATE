# El incidente de medición: se midió bien una pregunta que no era

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - la **cobertura de +17 tareas** (12,1 %). Con el juez nuevo son **+3 tareas (2,1 %)**; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
> - la **«célula débil»** (`smollm2-135m` nunca elegida). Con el juez nuevo **ninguna célula es débil**, aunque su nota media (0,2860) sigue siendo la peor; ver `docs/benchmarks/emergence-four-metrics-v4.md`.
>
> `docs/audit/category-error.md`


> Documentado el 31 de octubre de 2026, tras el prompt 50. Este fichero existe para que el error no se
> repita, no para repartir culpas: el agente de los prompts 47–49 fue honesto, los tests pasaban, los
> números estaban bien calculados y el gate estaba en verde. Aun así la conclusión era falsa.

## 1. Qué se midió y qué se creyó medir

**Se midió:** puntuación media de una configuración sobre 140 tareas fijas de un banco escrito a mano,
comparada con la puntuación media de la mejor célula sola.

**Se creyó medir:** si el conjunto de células es **más capaz** que sus partes.

No es lo mismo, y la diferencia no es de matiz. Las cuatro afirmaciones del
[ADR 0026](../adr/0026-pluricellular-ontology.md) son éstas, y ninguna es una media:

1. **Cobertura.** El conjunto resuelve tareas que ninguna célula sola resuelve.
2. **Redundancia.** Si una célula cae, el organismo sigue respondiendo.
3. **Bootstrap heterogéneo.** Una célula débil aporta algo, no sólo consume.
4. **Especialización.** Se elige la célula mejor **para esa tarea**, no la que gana en promedio.

Una configuración que cubre 17 tareas más que la mejor célula y falla en otras puede tener una media
**más baja** y ser, en el sentido del ADR, más capaz. La media lo oculta por construcción: es un
promedio, y un promedio no distingue «no lo tengo» de «lo tengo y no lo elegí».

## 2. Por qué el número salió igualmente, y por qué nadie lo vio

Cinco razones, y todas son buenas prácticas que se volvieron un problema:

- **El número era plausible.** 0,5833 contra 0,5857 es exactamente el tipo de diferencia pequeña que
  uno espera de un sistema que casi funciona. No había nada raro que investigar.
- **Los tests pasaban.** El análisis estaba bien escrito, con umbrales, tolerancias y un test que
  comparaba el veredicto publicado con la medida viva. La corrección del código nunca estuvo en duda.
- **El gate estaba en verde.** 18 de 18 pasos. Verde significa que el código hace lo que dice, no que
  lo que dice sea la pregunta correcta.
- **La métrica era la heredada.** `emergence.md` la definió en el prompt 47 y las tres mediciones la
  reutilizaron. Reutilizar el instrumento es buena ingeniería; reutilizarlo sin preguntar si mide lo
  que hace falta, no.
- **Nadie preguntó qué más había que medir.** Se midió una propiedad y se habló de cuatro.

## 3. Las dos señales que lo delataban

Ambas estaban en los propios informes, en letra impresa, y ninguna se trató como alarma.

### Señal 1 — el ADR avisaba de este error exacto, en su propio texto

El §Contexto del ADR 0026 dice:

> «Cuando la única métrica que se mide es la del router, todo acaba pareciendo un router. No fue un
> error de ejecución: fue la ontología filtrándose al criterio de aceptación.»

Y su condición de reapertura mide `calidad` con un banco de enrutado. **El ADR contiene el diagnóstico
del error que comete su propia cláusula.** Cuando un documento se contradice así, la contradicción es
el hallazgo, no una nota al pie.

### Señal 2 — el signo cambió al añadir una célula

```text
5 células : C 0,5631  >  Z 0,5452   ->  el organismo gana  (+0,0179)
6 células : C 0,5833  <  Z 0,5857   ->  el organismo pierde (−0,0024)
```

Un resultado que se invierte al añadir un elemento **no es una propiedad del sistema**: es una
propiedad de la lista de elementos. Es la definición operativa de «no es robusto». El
[ADR 0026.ter](../adr/0026-ter-third-and-final-measurement.md) lo reconoció por escrito —«no es que la
ventaja fuera pequeña, es que no era estable»— y **revirtió de todos modos**. Reconocer la fragilidad y
actuar como si no existiera es el fallo de método más caro de esta serie.

## 4. Lección para prompts futuros

Tres reglas, y la primera es la que habría evitado todo:

1. **Antes de aplicar una cláusula de reversión, comprobar que la métrica con la que se mide es la
   métrica que la promesa original exigía.** Si el ADR promete cuatro propiedades y su cláusula mide
   una, la cláusula está incompleta y hay que enmendarla, no obedecerla.
2. **Una conclusión que cambia de signo con un cambio pequeño no se publica como conclusión.** Se
   publica como inestabilidad y se investiga qué la causa. Aquí la causa era que se estaba midiendo
   otra cosa.
3. **Si un documento se contradice a sí mismo, eso es el hallazgo.** El ADR 0026 diagnosticó el error
   de medir sólo el router y luego lo cometió. La contradicción estaba a la vista en el mismo fichero.

## 5. Qué se hizo al respecto

[ADR 0027](../adr/0027-category-error-and-restoration.md): se restaura la ontología, se enmienda la
condición de reapertura para exigir las **cuatro** métricas, y se miden. Resultado: **una propiedad
demostrada, una a medias, dos fallidas**, y un hallazgo nuevo que la métrica anterior ocultaba —
el enrutado aprovecha 54 de las 78 tareas que el tejido cubre.

Ese hallazgo es lo más valioso que ha producido esta serie de prompts, y sólo se pudo ver al cambiar de
instrumento.
