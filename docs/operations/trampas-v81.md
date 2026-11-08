# Las cinco trampas de la ronda 81, y cómo se cayó en dos

> **Reglas:** R1, R2, R11, R72 · [ADR 0117](../adr/0117-release-v81.md) · **Tickets:** T55, T62
>
> Este documento existe porque la ronda 81 se equivocó **cinco veces** y cuatro de las equivocaciones
> producían un resultado plausible. Se escriben para que la ronda 82 no las repita.

## 1 · El oráculo: el eje de capacidad medía lo que no era

**Síntoma:** `6 solo-tejido / 0 solo-router`, `p = 0,031`, nivel `manifiesta`.

**Causa:** el script elegía la respuesta del tejido con `notas[celda][tarea]` — la nota del juez sobre
**la misma tarea que estaba midiendo**. Eso es un oráculo.

**Cómo se detectó:** por la **firma del resultado**. `solo_router = 0` es imposible en un banco real:
una selección que ve la respuesta **nunca puede ser peor** que cualquier otra regla. Un cero perfecto
no es una buena noticia, es una prueba de que la regla ve el futuro.

**Corrección:** elegir por acuerdo entre respuestas (*Self-Consistency*), ponderado por la confianza
declarada, y usar el juez **sólo después** para puntuar la respuesta ya elegida.

> **La lección general:** cuando una medición da un resultado demasiado limpio, la primera hipótesis
> no es «el sistema es bueno», es «la medición ve algo que no debería».

## 2 · La cola equivocada: una cifra calculada mal

**Síntoma:** con 4 ganadas sobre 16 discordantes, el `p` salía **`1,0`**.

**Causa:** la prueba de los signos sumaba la cola **por encima** de `k`. `1 − P(X ≤ 3) = 0,989`; al
doblar para las dos colas, `1,0`. Cuando el recuento está **por debajo** de `n/2`, la cola que importa
es la de abajo.

**Cómo se detectó:** validándola contra una cifra **ya publicada**. Con `k = 0` y `n = 22` da
`4,77e-07`, exactamente lo que publicó la ronda 80. Una prueba que reproduce un resultado anterior
conocido es una prueba que se puede usar; una que da `1,0` donde toca `0,0768` no.

**Corrección:** `min(k, n−k)`, es decir la cola pequeña, que es la definición simétrica de una prueba
de dos colas con `p = 0,5`.

## 3 · El contador que no contaba

**Síntoma:** `state_sync: 0` en `/health` después de una petición real.

**Causa:** el contador subía sólo si algún estado **entraba** en la pizarra. En un nodo sin pares no
entra ninguno, así que la capa aparecía en cero. Con ese diseño no se podía distinguir «la capa no
corre» de «la capa corre y no hay células»: **dos fallos distintos con la misma cifra**.

**Cómo se detectó:** el test de extremo a extremo, en su **primera** ejecución.

**Corrección:** el contador mide **ejecuciones de la capa**; cuántas células hay lo dice
`cells_on_board`. Son dos hechos y necesitan dos números.

> **Esto es lo que R83 compra.** Un `grep` de `CellBus` en `ingress.rs` habría pasado con el contador
> roto y con la capa sin ejecutarse de verdad.

## 4 · El filtro que ocultaba un nicho

**Síntoma:** el pool salía con **un** `Specialist` cuando la tabla de nichos mostraba **dos** células
ganando categorías distintas.

**Causa:** el script filtraba los especialistas a `{candidato, mejor_previo}` y reducía a uno lo que
la propia tabla decía que eran dos.

**Cómo se detectó:** leyendo el detalle por categoría en lugar de quedarse con el resumen.

**Corrección:** cada célula que gana al menos un nicho es `Specialist`. La restricción no estaba en la
realidad, estaba en el script.

> **La lección:** un cuello puede estar en el instrumento y parecer que está en el objeto. La ronda 80
> concluyó «falta un modelo»; en parte, lo que faltaba era **ver** el que ya había.

## 5 · El manifiesto del corpus, regenerado antes de tiempo

**Síntoma:** la puerta falló en el paso 4 con dos tests: `test_el_manifiesto_versionado_coincide_con_el_arbol`
y `test_el_entrenador_lee_el_manifiesto_fijo`.

**Causa:** el manifiesto del corpus se regeneró **antes** de terminar de escribir documentos. Seis
documentos nuevos quedaron «en el disco pero no en el manifiesto».

**Cómo se detectó:** la puerta, que es exactamente para lo que está.

**Corrección:** regenerar el manifiesto **después** de la última escritura de documentos, y volver a
pasar la puerta. **El orden importa y es fácil equivocarse**: el manifiesto tiene que ser lo último
que se toca antes de la puerta.

> **La lección:** este es el único de los cinco que no producía un resultado plausible. Los otros
> cuatro sí, y por eso son más peligrosos.

## Lo que los cinco tienen en común

**Cuatro de los cinco producían un número que se podía publicar sin que nadie sospechara.** El oráculo
daba un eje `manifiesta`; la cola mal sumada daba «ninguna evidencia»; el contador en cero parecía una
capa no cableada; y el filtro del pool daba un resultado coherente con lo que decía la ronda anterior.

**Los cuatro se detectaron con comprobaciones cruzadas**, no leyendo el código con más cuidado:

| error | qué lo delató |
| --- | --- |
| el oráculo | una firma imposible en el resultado (`solo_router = 0`) |
| la cola | la reproducción de una cifra ya publicada |
| el contador | un test de extremo a extremo |
| el filtro del pool | leer el detalle en vez del resumen |
| el manifiesto | la puerta |

**La regla práctica:** cada cifra nueva necesita **al menos una comprobación que no sea ella misma**.
Un resultado que sólo se sostiene en sí mismo no está comprobado.
