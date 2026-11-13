# Presupuesto de generación de la ronda 93, repartido por fase (R157)

- **Ronda:** 93 · **Fecha:** 2026-11-19 · **ADR:** [0202](../adr/0202-budget-priority.md)
- **Tope de R124:** 500 generaciones · **Declarado aquí:** 419 · **Margen sin repartir:** 81

## 1 · El reparto

| fase | generaciones | justificación |
| --- | ---: | --- |
| 3 · el brazo truncado, re-medido | 175 | 140 del brazo sin instrucción más 35 de la cola del brazo con instrucción. **Regla 1 de R157**: cierra un hueco del instrumento, y un instrumento roto hace falsas todas las medidas que dependen de él |
| 5 · los cuatro bancos compuestos | 244 | cierra el cuello que el ADR 0197 nombró y la deuda `V90-4`, abierta desde la ronda 90. **Regla 2**: deuda ya declarada, con dueño y con cifra |
| 0 · declarar las cinco reglas | 0 | lee del árbol y escribe ADR: no genera. Cero explícito, no omitido |
| 1 · el contrato de tres parámetros | 0 | código y documento: `build-contrato-v93.py` compone el artefacto, no consulta al modelo |
| 2 · la unidad de la meta | 0 | corrige una constante y una división: la cifra sale del artefacto de la ronda 92, no de una corrida nueva |
| 4 · el sesgo medido y su dirección | 0 | lee el volcado de la fase 3: el sesgo es una función de las truncadas, no una medición aparte |
| 6 · ejes, manifestación y tablero | 0 | recalcula desde los artefactos de la fase 5 |
| 7 · el techo, el hardware y la decisión | 0 | decisión sobre cifras ya medidas |
| 8 · el release | 0 | emite el bloque de cierre leyendo la capacidad del árbol |
| 9 · el traspaso | 0 | corta y reanuda: no genera |

**Los dos trabajos caros suman 419 y cierran huecos ya abiertos.** Ninguno abre deuda nueva, que es lo
que la regla 3 de R157 exige para no ordenarlos detrás de cualquier ocurrencia.

## 2 · Las tres reglas de prioridad

1. **Primero lo que cierra un hueco del instrumento.** Medir sobre un instrumento roto es gastar dos
   veces: la medida y la re-medida.
2. **Después lo que cierra una deuda ya declarada.** `V90-4` lleva abierta desde la ronda 90 y tiene
   dueño; compite con ventaja frente a un ítem nuevo.
3. **Último lo que abre un frente nuevo.** Abrir un frente con el presupuesto que hacía falta para
   cerrar otro es cómo se llega a una ronda con dos ítems en `medido: false`.

## 3 · El margen de 81

No se reparte. Un presupuesto repartido al 100 % antes de empezar no tiene con qué responder a lo que
la ronda descubra, y esta ronda descubre cosas —la de la ronda 92 fue que el brazo truncó—. Se gasta
solo si aparece un hueco **de instrumento**, y con la justificación escrita antes de gastarlo.

## 4 · Lo que se hace si una fase se queda corta

No toma prestado de la siguiente. Se declara el hueco con su comando (R51) y el paso de la puerta
declara la rama ausente. Lo que **no** se hace es cerrar la fase con `medido: false` por «no cabe en la
ronda»: eso es lo que pasó en la ronda 92 y por eso existe R157.

## 5 · El gasto real, al día

**No va en tabla a propósito.** La regla 157 suma las tablas del documento para comprobar el tope de
500; una segunda tabla con el mismo gasto lo contaría **dos veces** y publicaría un total inventado.
Se escribe como lista y el reparto declarado sigue siendo el de §1.

- **Fase 0** — 0 de 0. Lee del árbol y escribe ADR: no genera.
- **Fase 1** — 0 de 0. Código y documentos.
- **Fase 2** — 0 de 0. Corrige una constante y una división.
- **Fase 3** — **175 de 175. Desvío 0.** 140 del brazo sin instrucción más 35 de la cola del otro.
- **Fase 4** — 0 de 0. Lee del árbol: tres artefactos y dos A/B sobre tareas comunes.
- **Fase 5** — **234 de 244. Desvío −10.** 39 piezas × 6 celdas del banco que da la base. Las 10 de
  margen no se gastan: el banco no tiene más piezas. Los otros tres bancos cuestan 798 y no caben.
- **Fases 6–9** — pendientes. Declaradas en cero; recalculan desde los artefactos de la fase 5.

**La fase 3 se gastó entera y sin desvío, aunque se interrumpió una vez.** La sesión se suspendió tras
26 generaciones con el tope en 256. Se resolvió sin gastar de más: la evidencia de esas 26 se conservó
como artefacto (`examples/calidad-banco-v93-tope256.json`), el tope subió con esa medición delante y el
medidor aprendió a **reanudar** desde el volcado. Las 26 no se volvieron a pagar.

Se actualiza al cerrar cada fase, contra lo declarado, para que el desvío se vea durante la ronda y no
al publicar el bloque de cierre.
