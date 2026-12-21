# ADR 0199 · El contrato de generación tiene tres parámetros, y los tres se verifican (R154)

- **Fecha:** 2026-11-19
- **Ronda:** 93
- **Estado:** aceptado
- **Continúa:** [ADR 0192](0192-one-generation-contract.md) (ronda 92, contrato único)

## Contexto

La ronda 92 cerró la divergencia entre el banco y el binario declarando **un** contrato: la
instrucción de sistema, con su `sha256`, idéntica en el arnés y en el producto. El contrato quedó
publicado en `examples/contrato-generacion-v92.json` y la regla R149 comprueba que la huella del
banco y la del binario coinciden.

El contrato real de una generación no tiene un parámetro, tiene tres:

| parámetro | qué decide | quién lo verificaba en la ronda 92 |
| --- | --- | --- |
| **instrucción** | qué se le pide al modelo | R149, con huella |
| **`max_tokens`** | cuándo se le corta | **nadie** |
| **plantilla** | en qué formato se le habla | **nadie** |

El segundo no es cosmético: **es el que trunca**. Un `max_tokens` demasiado bajo no devuelve un error,
devuelve una respuesta a medias con `finish_reason = "length"`, y un arnés que no mira ese campo la
puntúa como una respuesta.

## Decisión

El contrato de generación declara los tres parámetros y **los tres viajan con huella**:

1. `instruccion` — el texto exacto, o la declaración explícita de que el brazo no lleva (`null` más un
   campo `instruccion_ausente: true`). Un contrato que no dice nada de la instrucción no es un brazo
   sin instrucción: es un contrato incompleto, y los dos casos no se confunden.
2. `max_tokens` — entero positivo, obligatorio. Es el parámetro que produce el truncamiento.
3. `plantilla` — el identificador del formato (chat, completion, few-shot). Dos plantillas distintas
   son dos sistemas distintos aunque compartan instrucción.

`sha256_conjunto` sella **los tres** juntos: si alguien cambia el tope sin decirlo, la huella deja de
coincidir.

## El recuento de truncadas

El contrato no basta: hay que **contar lo que se cortó**. `examples/truncamiento-v93.json` publica,
por brazo:

| campo | qué es |
| --- | --- |
| `brazo` | el identificador del brazo |
| `n` | cuántas generaciones se hicieron (denominador obligatorio) |
| `truncadas` | cuántas acabaron con `finish_reason = "length"` |
| `porcentaje` | `truncadas / n × 100` |
| `no_comparable` | por qué ese brazo no se compara, si lo declara |

Un porcentaje sin `n` no se publica: es la lección de la ronda 80, donde un cociente con el
denominador elegido después de ver el numerador dio la respuesta contraria.

## El umbral de comparabilidad

**20 %.** Por encima de esa tasa el brazo **no se compara**: se marca `no_comparable` con su motivo y
el trade se re-emite sobre la intersección de tareas en las que ninguna rama truncó (ADR 0198).

El umbral está por encima de una tasa de corte anecdótica y por debajo de cualquier tasa que mueva una
media de 140 tareas en más de un punto de nota. No se ha calibrado con la ronda 93 a la vista: se fija
aquí, antes de medir, y si el resultado es incómodo se publica el resultado, no se mueve el umbral.

## Consecuencias

- El paso **133** de `verify.sh` comprueba los tres parámetros y el recuento. Mientras no exista el
  artefacto declara el hueco con su comando (`.venv/Scripts/python.exe scripts/build-contrato-v93.py`).
- Un brazo con `porcentaje > 20` y sin `no_comparable` pone el paso en **rojo**. Probado a la inversa
  con una huella falsa y con un brazo truncado al 100 % sin marcar (R1).
- Todo artefacto de medición que publique nota o tokens por tarea desde esta ronda cita el `n` y las
  truncadas de su brazo, o no se compara.
- El coste es una columna más en cada volcado; el beneficio es que el próximo trade no puede confundir
  «escribió menos» con «dejó de escribir».
