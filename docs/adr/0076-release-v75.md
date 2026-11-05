# ADR 0076 · Release `v4.1.0` — el gate se cumple por un transporte, no por la tesis

- **Estado:** aceptado
- **Fecha:** 2026-11-06
- **Cumple:** R38 (≥ 2,00 puntos de capacidad por release), R11 (ninguna cifra sin el documento que
  la mide) y R51 (los 51 tickets cerrados antes de emitir).
- **Nota de numeración:** el enunciado de la ronda pedía `docs/adr/0075-release-v75.md`, y el
  **0075 ya estaba tomado** por [`0075-remaining-tickets-v75.md`](0075-remaining-tickets-v75.md).
  Se numera 0076 para que nadie busque un release en el 0075.

## 1 · La decisión

> **La ronda emite `v4.1.0`.**

El [ADR 0075](0075-remaining-tickets-v75.md) §8 escribió el criterio **antes** de medir:

> «≥ 72,28 % → `v4.1.0`; si no, `v4.0.5`»

La capacidad de sistema cierra en **73,16 %**. 73,16 ≥ 72,28. La regla se aplica.

## 2 · La cifra, y el giro que hay que contar

| | capacidad | umbrales `v4.0.3` |
| --- | ---: | ---: |
| capacidad al abrir la ronda | 70,28 % | 64,74 % |
| cierre, sin el transporte Bluetooth | 71,76 % | 66,23 % |
| **cierre, con el transporte Bluetooth** | **73,16 %** | **67,63 %** |
| **delta de la ronda** | **+2,88** | **+2,89** |
| exigido por R38 | +2,00 | +2,00 |

**A mitad de la ronda la decisión era `v4.0.5`.** Con 71,76 % y +1,49 de delta, R38 no se cumplía y
faltaban 0,51 puntos. Está escrito —y se conserva— en
[`capacity-delta-v75.md`](../operations/capacity-delta-v75.md) §4, con el desglose de dónde iban a
salir. Después se cerró el ticket T24, el segundo transporte de primera, y el ítem
`interfaces_de_primera` pasó de **0,600 a 0,800**.

**Y ahí está el error que hay que publicar, porque estaba escrito y era mío:** el análisis de §4
estimó ese transporte en **+0,0070 puntos**. Aportó **+1,40**. La estimación se equivocó en un factor
de **200** por una razón trivial y vergonzosa: se calculó `0,1 × 0,07 = 0,007` y se leyó como puntos
de capacidad cuando son **fracción** —0,70 puntos—, y encima el salto fue de dos quintos del ítem y
no de uno. De haber acertado, la decisión de release habría sido la correcta desde el principio en
vez de corregirse a mitad.

Lo que **no** cambió: el 92 % de los 0,51 que faltaban seguía siendo la resolución del organismo, y
eso sigue sin resolverse. El release entra por la puerta de la **disponibilidad**, no por la de la
tesis. Ver §6.

## 3 · Lo que entra en `v4.1.0`

1. **El perfil v4, con el juez del resultado.** `expert-profiles-v4.json` cambia el contador de
   tokens por `EmbeddingJudge`, mide **20 tareas por categoría** en vez de 5, usa **5 pliegues** y
   declara la latencia de fuera. El recuento de nichos pasa de **cuatro a dos**
   ([`profile-correction-v75.md`](../benchmarks/profile-correction-v75.md)).
2. **La tesis, cerrada con el instrumento bueno.** −0,1605, IC95 [−0,1993, −0,1251], 103 tareas de
   140 peores. La falsación del [ADR 0042](0042-thesis-v39.md) **no era del instrumento**
   ([`thesis-v75.md`](../benchmarks/thesis-v75.md)).
3. **La frontera de Pareto con cinco dimensiones y dos lecturas.** 5 de 9 con oráculo, 5 de 8 sin él.
   El nicho sale de la frontera **sólo** por culpa del oráculo, que no es desplegable
   ([`pareto-frontier-v75.md`](../benchmarks/pareto-frontier-v75.md)).
4. **La especialización medida.** A gana 3 de 6 dimensiones, B gana 2, C empata 1. La conclusión es
   especializar **2 de 7** categorías —las que sobreviven a Holm— y repartir las otras 5
   ([`fase-5-closures-v75.md`](../operations/fase-5-closures-v75.md)).
5. **El cuarto y el quinto transporte de primera.** `movil.rs` (11 tests) y `bluetooth.rs`
   (14 tests), los dos con segmentación y reensamblado reales sobre socket. `interfaces_de_primera`
   de **0,400 a 0,800**, más el arnés `scripts/test-multitransporte.ps1` que los ejercita juntos.

## 4 · Lo que el release arrastra y hay que leer

- **La cobertura del organismo es cero.** `utility_matching` no resuelve ninguna de las 140 tareas
  por encima de 0,70. Está en la frontera de Pareto por tokens y redundancia, y eso **no lo salva**.
  El release sube por disponibilidad; el producto sigue sin resolver.
- **El bandido pierde con las cinco semillas.** Media 0,4696, desviación 0,0277; la mejor semilla
  (0,5154) sigue perdiendo contra la constante (0,5645) por −0,0491.
- **La latencia no mejoró.** `ttft` 208,4 ms con mediana de tres; las tres palancas medidas quedaron
  dentro de un ruido de máquina del 21,2 % y **no se adopta ninguna**
  ([fase 4](../operations/fase-4-closures-v75.md) §3).
- **El hardware sigue al 0 %.** ARM64 no se ha compilado nunca, el laboratorio Docker no se ejecuta y
  no hay una segunda máquina física. El transporte Bluetooth **no se ha probado sobre radio**: no hay
  adaptador, y `BtStream::radio_ejercida()` devuelve `false` (R10).

## 5 · Condiciones de la etiqueta

`tag-release.sh` se niega a etiquetar si:

1. `verify.sh` no termina en verde con los **42** pasos anunciados y ejecutados;
2. el árbol no está limpio (`git status --porcelain` vacío);
3. `Cargo.toml`, `CHANGELOG.md` y `CITATION.cff` no declaran la misma versión;
4. `origin/main` no está a la altura de `HEAD`.

La `v3.9.0-rc1` se etiquetó sin volver a pasar la puerta y dejó cuatro tests rojos en `main`. Esa es
la razón de que las cuatro condiciones estén escritas y de que la cuarta exista.

## 6 · Lo que este release **no** significa

**No significa que el organismo funcione.** El +2,88 de capacidad viene de dos transportes que
funcionan y de un instrumento que dejó de mentir. La tesis, medida con el instrumento bueno, pierde
−0,1605 con el intervalo entero por debajo de cero.

Un `v4.1.0` que se leyera como «el tejido ya gana» sería falso. Se lee así: **el sistema está mejor
medido, tiene dos interfaces más y una configuración de despliegue elegida con datos. El organismo
sigue sin resolver ninguna tarea.**

Lo que desbloquearía eso es una sola cosa, y no es un ticket de código: que el organismo resuelva.
Las tres condiciones de reapertura están en [`thesis-v75.md`](../benchmarks/thesis-v75.md) §5
—modelo nuevo en el pool, banco de más de 160 tareas, o cambio de vara de medida—. Mientras no se
cumpla ninguna, la cifra es −0,1605.
