# ADR 0202 · El presupuesto se reparte por prioridad, y cada reparto se justifica (R157)

- **Fecha:** 2026-11-19
- **Ronda:** 93
- **Estado:** aceptado
- **Continúa:** [ADR 0190](0190-retired-instruments-charged.md) (R124, ronda 89)

## Contexto

R124 obliga a declarar el presupuesto de generación y a ejecutarlo, y prohíbe abrir ronda con más de
**500** generaciones pendientes. Se cumplió durante cinco rondas con una tabla de dos columnas:
`generaciones` y `celulas`.

El agujero aparece cuando el presupuesto **se agota a mitad de ronda**. En la ronda 92 se gastaron 283
de las 300 declaradas en la fase 6 y la fase 8 se cerró con dos ítems en `medido: false` por «no cabe
en la ronda». La tabla decía la verdad —se declaró 300 y se ejecutaron 283— y aun así la ronda cerró
con un hueco, porque el presupuesto **no estaba repartido**: se gastó por orden de llegada.

Un presupuesto sin reparto es una cola, y una cola se sirve por orden de llegada, no por lo que mueve
la cifra.

## Decisión

El presupuesto se declara **repartido por fase**, con tres columnas obligatorias:

| columna | qué exige |
| --- | --- |
| `generaciones` | entero ≥ 0 por fase; las fases que solo leen del árbol, corrigen código o deciden declaran **0** explícito, no se omiten |
| `justificación` | texto: **qué hueco cierra** ese gasto y por qué va antes que el resto |
| `total` | **≤ 500**, y es el total, no la suma de lo que sobró |

## Las tres reglas de prioridad

Cuando dos trabajos compiten por el mismo presupuesto, el orden no se decide en el momento:

1. **Primero lo que cierra un hueco del instrumento.** Un instrumento roto hace falsas todas las
   medidas que dependen de él, incluidas las de rondas futuras. Medir sobre él es gastar dos veces.
2. **Después lo que cierra una deuda ya declarada.** Un ítem nombrado en un ADR anterior y no pagado
   compite con ventaja frente a un ítem nuevo: la deuda ya tiene dueño y ya se anunció.
3. **Último lo que abre un frente nuevo.** Abrir un frente con el presupuesto que hacía falta para
   cerrar otro es cómo se llega a una ronda con 84 tickets y dos ítems en `medido: false`.

## El reparto de la ronda 93

| fase | generaciones | justificación |
| --- | ---: | --- |
| 3 · el brazo truncado, re-medido | **175** | 140 del brazo sin instrucción + 35 de la cola del brazo con instrucción. **Regla 1**: cierra un hueco del instrumento, no abre uno nuevo |
| 5 · los cuatro bancos compuestos | **244** | cierra el cuello que el ADR 0197 nombró y la deuda `V90-4`, abierta desde la ronda 90. **Regla 2** |
| 0, 1, 2, 4, 6, 7, 8, 9 | **0** | leen del árbol, corrigen código o deciden. Cero explícito, no omitido |
| **total** | **419** | **≤ 500** ✔ y quedan 81 de margen |

Los dos trabajos caros cierran huecos **ya abiertos**. Ninguno abre deuda nueva, que es exactamente lo
que la regla 3 exige para no ordenarlos después de cualquier ocurrencia.

## El margen de 81

No se reparte. Un presupuesto que se reparte al 100 % antes de empezar no tiene con qué responder a lo
que la ronda descubra —y la ronda 93 descubre cosas, como cualquier ronda que mide—. Se gasta solo si
aparece un hueco de instrumento y con la justificación escrita **antes** de gastarlo.

## Consecuencias

- El paso **136** de `verify.sh` lee `docs/operations/presupuesto-v93.md`, suma la columna de
  generaciones, exige justificación en cada fila y comprueba el total contra 500. Probado a la inversa
  con un presupuesto que suma 800: rojo.
- Una fase que se quede sin su parte **no toma prestado** de la siguiente: se declara el hueco con su
  comando, que es lo que R51 permite y lo que R124 prohíbe repetir tres rondas con la misma excusa.
- `estado-ronda.py` publica el gasto por fase contra lo declarado, para que el desvío se vea durante la
  ronda y no al cerrarla.
