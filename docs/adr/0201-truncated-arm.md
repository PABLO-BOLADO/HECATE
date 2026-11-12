# ADR 0201 · Un brazo truncado no es un brazo: el sesgo tiene dirección (R156)

- **Fecha:** 2026-11-19
- **Ronda:** 93
- **Estado:** aceptado
- **Depende de:** [ADR 0199](0199-contract-three-params.md) · [ADR 0198](0198-errata-0197.md)

## Contexto

El ADR 0199 declara el tercer parámetro del contrato y su recuento. Este ADR resuelve la pregunta que
queda detrás: **qué se hace con el número cuando el brazo truncó**.

La tentación es descartar el brazo. Es peor que no descartarlo, por dos motivos:

1. Descartarlo **pierde la información de cuánto truncó**, que es la que dice si el sesgo es
   despreciable o decisivo.
2. Descartarlo deja el banco con los brazos que uno eligió, y elegir el denominador después de ver el
   numerador es el defecto que la ronda 80 ya pagó una vez.

## El sesgo no es simétrico, y ese es el punto

Un truncamiento no añade ruido: **desplaza**. Y desplaza en una dirección que se puede escribir antes
de medir:

| magnitud | qué hace el corte | dirección |
| --- | --- | --- |
| tokens por tarea | lo que no se escribió no se cuenta | **baja** el recuento |
| nota del banco | la solución queda incompleta | **baja** la nota |
| latencia p50 | se genera menos texto | **baja** el tiempo |
| throughput | menos tokens en menos tiempo | **sube** el cociente |

Tres magnitudes bajan y una sube. Si el brazo truncado es el barato —el que ahorra tokens—, el
truncamiento **le regala** el ahorro de tokens y le **cobra** la nota, y las dos cosas empujan el
trade en la dirección del resultado que el trade quería demostrar. Un brazo truncado no compite en
desventaja: compite **en otra prueba**.

## Decisión

1. **El truncamiento se cuenta siempre**, por brazo, con su denominador: `truncadas / n`. Un porcentaje
   sin `n` no se publica.
2. **Hasta el 20 %** el brazo es comparable; se publica el trade con su tasa de corte al lado.
3. **Por encima del 20 %** el brazo se marca `no_comparable` con su motivo y el trade se re-emite
   sobre la **intersección de tareas en las que ninguna de las dos ramas truncó**. La intersección se
   calcula por `id` de tarea, se publica, y las tareas que salen se nombran —no se dice «140 tareas»
   cuando fueron 96—.
4. Si la intersección baja de **70 tareas**, el trade **no se publica**: no hay potencia para
   sostenerlo. R73 se aplica antes de concluir, no después.

## El documento

`docs/operations/truncamiento-v93.md` publica, por brazo: el tope de `max_tokens`, el `n`, las
truncadas, el porcentaje, la **dirección del sesgo** sobre las cuatro magnitudes de la tabla, y el
umbral de comparabilidad con su justificación. Los cuatro elementos son obligatorios; el paso **135** de
`verify.sh` los exige, y con el documento sin la dirección del sesgo se pone en rojo (probado a la
inversa, R1).

## Por qué `truncamiento` y no `error`

Porque no es un error: es un **límite del contrato** que se manifiesta en la salida. Un `HTTP 500` es un
fallo del sistema; un `finish_reason = "length"` es el sistema funcionando dentro de un presupuesto que
se quedó corto. Confundirlos lleva a arreglar el síntoma —subir el tope— sin arreglar la causa, que es
que el contrato no declaraba el tope y por eso nadie sabía que existía.

## Consecuencias

- Cada volcado de medición gana una columna. Los análisis que no la lean quedan marcados como
  incomparables, no como válidos.
- La intersección se publica como artefacto propio cuando se usa, para que otra ronda pueda recalcular
  el trade sin volver a medir (R123: un concepto, una cifra).
- El umbral del 20 % y el suelo de 70 tareas se fijan **antes** de ver el resultado de la ronda 93. Si
  el resultado cae del lado incómodo, se publica el resultado.
