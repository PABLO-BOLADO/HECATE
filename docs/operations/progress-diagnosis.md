# Por qué la cifra baja: diagnóstico del `compute-progress.py`

> Ticket T2 del prompt 72. Diagnóstico del instrumento, no del proyecto. Cada afirmación lleva el
> comando o la aritmética que la respalda.
>
> **Respuesta corta:** la cifra no mide el proyecto. Mide **cuánto del plan original resultó ser
> cierto**. Cuando una hipótesis se falsa, la cifra baja, aunque el sistema sea mejor.

## 1 · El histórico real: tres valores distintos, no seis

| commit | fecha | cifra | qué la movió |
| --- | --- | ---: | --- |
| `c3e0198` | 2026-11-01 | **37,56 %** | mapa inicial con evidencia |
| `e1afc4e` | 2026-11-02 | **37,06 %** | routing 15 → 10 |
| `942973d` | 2026-11-02 | **36,56 %** | routing 10 → 5 (ADR 0043) |
| `b13dc3c` … `HEAD` | 2026-11-02 | 36,56 % | sin cambio |

El enunciado del prompt dice seis releases con 37,56 / 37,06 / 37,06 / 36,56 / 36,56 / 36,56. En git
solo hay **tres valores distintos**: `v3.9.0` y `v3.9.1` comparten documento, así que no hay seis
cifras, hay tres. La diferencia no cambia el diagnóstico, pero conviene decirlo.

## 2 · La causa, con aritmética exacta

`compute-progress.py` hace **media sin ponderar dentro de cada fase** y luego pondera por fase:

```python
medio = sum(valores) / len(valores)  # cada ítem pesa lo mismo dentro de su fase
contribucion = medio * peso  # la fase pesa lo suyo
```

La fase «software» pesa **0,5** y tiene **5 ítems**, así que cada ítem aporta **0,1 puntos** del total.

`routing` pasó de **15 a 5**: diez puntos de ese ítem.

$$10 \times 0{,}1 = 1{,}00$$

Y el total pasó de 37,56 a 36,56: **exactamente 1,00**. Comprobado también al revés:

```
Si routing volviera de 5 a 15: +1.00 -> 37.56
```

**Toda la bajada de cinco releases es un solo ítem.** No es una tendencia: es un ítem moviéndose tres
veces, y las otras dos subidas parciales no se registraron porque nadie subió otro ítem.

## 3 · Los cuatro defectos del instrumento

### 3.1 · Confunde capacidad con resultado de la hipótesis

El ítem dice `routing (linea cerrada por ADR 0043)` con valor **5,0**. Eso no significa «el routing
está al 5 % de hecho». Significa «la línea de investigación se cerró». Son afirmaciones distintas:

| lo que el ítem dice | lo que el sistema hace |
| --- | --- |
| routing al 5 % | enruta por calidad al mejor experto disponible y **gana** al azar (0,5645 frente a 0,4801) |
| | sabe que **ninguna** política dinámica bate a la constante, y por eso usa la constante |
| | eso es un sistema **funcionando**, no un sistema al 5 % |

Un sistema que descubre que su mejor política es la constante y la usa **está completo** en ese ítem.
Lo que está a cero es «una política dinámica bate a una constante», que es una **pregunta de
investigación**, no una capacidad.

**Consecuencia medible: investigar resta.** Cada falsación documentada baja la nota. La métrica premia
no haber mirado.

### 3.2 · Tiene techo 65 %, y se publica como si fuera 100 %

```
Fase 2 · hardware   peso=0.35   medio=0.00   aporta=0.00
```

El 35 % del peso está en hardware a cero. Aunque **todo** lo demás fuera perfecto, la cifra máxima
sería **65,0**. Un porcentaje cuyo máximo es 65 no es un porcentaje: es una fracción de un plan que
nunca se completará tal como se escribió.

Y hay un problema añadido: los cuatro ítems de hardware valen lo mismo (0,0875 cada uno), aunque
`compilacion ARM64` ya está **resuelta** (binario de 7 247 808 B, `e_machine=0xb7`) y sigue a 0 porque
lo que falta es la placa.

### 3.3 · La media sin ponderar iguala cosas de tamaño muy distinto

`arquitectura (10 crates, protocolo, tejido)` y `NCM (3 usos validados, 1 activado)` pesan **los dos
0,1**. La primera es el esqueleto del proyecto; la segunda es una línea de investigación secundaria.

### 3.4 · El titular oculta cuánta opinión lleva dentro

Tres ítems son `juicio`, no `medido`: `NCM` (40), `documentacion` (65), `reproducibilidad` (65) y
`monitorizacion` (30). Suman **4,42 puntos** del 36,56 — el **12 %** del titular es opinión con
formato de dato. El script lo declara en la línea de detalle, pero el número que se cita en el
CHANGELOG y en el README no lo lleva al lado.

## 4 · Lo que la cifra NO mide y debería

1. **Cuántas tareas resuelve de verdad.** Hay el dato: **39 de 140** con el umbral 0,7
   (`emergence-rescored.json`). No aparece en ninguna parte del cálculo.
2. **Cuánto sobrevive a un fallo.** Hay el dato: 1 petición perdida de 70 = **1,43 %**
   (`route-d-failover.json`). Tampoco aparece.
3. **Cuántos transportes soporta.** TCP, UDP y QUIC existen y están probados; WiFi, Bluetooth y
   Ethernet no son ciudadanos de primera. Es el eje del prompt 72 y vale **cero** en la métrica
   actual, porque el plan original no lo contemplaba.
4. **Cuánto cuesta cada respuesta.** 20,2 tokens y 2 859 ms de p50. No puntúa.
5. **Cuánto se ha aprendido.** Diez falsaciones documentadas con ADR valen **menos** que ninguna,
   porque bajan ítems. Debería ser al revés: descubrir que una vía no funciona es el único activo
   que este proyecto ha producido de forma consistente.

## 5 · El veredicto

La métrica no está rota: **mide otra cosa de la que dice medir**. Mide *cuánto del plan v4 resultó
cierto*, y se publica como *progreso del proyecto*. Con esa definición, la cifra baja cuando el
proyecto mejora, y eso es exactamente lo que ha pasado cinco releases seguidos.

No se arregla subiendo números a mano. Se arregla cambiando la pregunta:

> ¿qué puede hacer el sistema **hoy**, con un comando que lo demuestre?

Eso es la métrica de capacidad del ticket T3. Y la cifra que salga **no será comparable con 36,56 %**,
porque es otra cantidad. Compararlas sería el error que este documento denuncia.
