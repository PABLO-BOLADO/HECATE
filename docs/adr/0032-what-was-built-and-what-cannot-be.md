# ADR 0032 · Lo que se construyó, lo que se falsó y lo que no se puede construir aquí

> **Nota de coherencia (v3.9.0)**
> Este documento cita cifras medidas con el juez anterior (ADR 0033), que premiaba la
> longitud: un loro que repite el enunciado ganaba a la respuesta correcta en 140 de 140
> tareas. El ADR 0035 revisa el diagnóstico. **La cifra se conserva como se publicó** —no se
> borra— pero está superada en:
>
> - el **NCM de 2,666 bits/byte**. Sobre el manifiesto congelado son **2,720 bits/byte** (+22,2 % sobre bz2); ver `docs/benchmarks/ncm-entropy.md`.
>
> El conjunto de documentos que produce la cifra vigente está congelado en
> `examples/ncm-test-manifest.txt` (16 rutas). Toda cifra de bits/byte de este documento que no lo
> cite es histórica y no se puede comparar con la actual.
>
> `docs/adr/0032-what-was-built-and-what-cannot-be.md`

- **Estado:** aceptado
- **Fecha:** 2026-11-01
- **Número:** 0032. El **0030** lo ocupaba otra línea de trabajo; el **0031** es el del fallback.

---

## Contexto

El prompt 55 pedía **34 tickets** con cuatro condiciones de volumen: ≥ 8 implementados, ≥ 4 usos NCM
nuevos, ≥ 4 papers implementados y ≥ 4 invenciones híbridas con A/B. Su regla 7 dice: *«Si no se
cumplen, el release se cancela y se documenta.»*

**No se cumplen.** Este ADR documenta qué se hizo, qué se falsó y por qué el resto no se pudo hacer,
en lugar de rellenar tickets con prosa.

---

## Lo que sí se hizo, con número

| Ticket | Qué | Resultado |
| --- | --- | --- |
| **5** | Codificador aritmético E1/E2/E3 + la NCM como modelo de entropía | **IMPLEMENTADO**. 2,666 bits/byte frente a 3,467 de bz2 = **+23,1 %**, fuera de muestra, roundtrip exacto en 13/13 documentos. **Re-medido en el prompt 57 al pasar `test` de 13 a 14 documentos: 2,678 bits/byte y +22,9 %.** |
| **7** | Perplejidad NCM como señal de dificultad | **FALSADO**. AUC **0,499**, azar puro |
| **16** | Longitud del enunciado como señal | AUC **0,770**, pero como política **−11,0 %** de margen |
| **23** | Perplejidad + confianza como feature | **FALSADO**. 0,726 < 0,767 de la confianza sola |

## El hallazgo que reordena el problema

Tres señales de entrada medidas y tres fracasos al convertirlas en política:

| Señal | AUC prediciendo el fallo | Margen capturado como política |
| --- | --- | --- |
| Confianza | 0,767 | −6 % (v3.7.0) |
| Longitud | **0,770** | **−11 %** |
| Perplejidad NCM | 0,499 | no aplica, es azar |

**Predecir el fallo y saber a quién dárselo son dos preguntas distintas, y sólo la primera tiene
señal.**

| Pregunta | Evidencia |
| --- | --- |
| «¿Va a fallar la constante?» | AUC 0,767–0,770, señal clara |
| «¿Qué célula lo hará mejor?» | deltas por dimensión +0,02 a +0,04, IC cruza cero |

Se puede saber con 77 % de acierto que una tarea va a fallar **y no saber a quién pasársela**. Eso
explica de una vez los tres fracasos anteriores y cierra la línea de «buscar otra señal de entrada»:
el cuello de botella está en la **alternativa**, no en el disparador.

---

## Lo que no se pudo hacer, con el motivo concreto

| Ticket | Bloqueo | Qué haría falta |
| --- | --- | --- |
| 8, 28 (NCM-KV, NCM-MLA-KV) | No hay acceso al KV cache real de `llama-server` por su API HTTP | Un build con instrumentación, o `llama.cpp` enlazado como librería |
| 11 (NCM federado) | Requiere dos nodos con NCM y un emisor/receptor instrumentado sobre `mesh-net-emulator` | Sesión dedicada; el emulador existe pero no está cableado a la NCM |
| 12 (tokenizer NCM) | Entrenar un tokenizador nuevo es horas de cómputo y no cabe aquí | Presupuesto de entrenamiento |
| 18 (SnapMLA / FP8) | El binario `llama-server` instalado no expone `--mla` ni `--fp8` | Recompilar `llama.cpp` con soporte y verificar que la GPU lo admite |
| 19 (ConsRoute) | Requiere hidden states del prefill; la API HTTP no los devuelve | Igual que 8 |
| 20 (TaMP) | Requiere top-k logits del modelo grande; no expuestos | Igual que 8 |
| 21 (DASD, speculative) | Requiere `llama-server` con `--draft-model`; el binario no lo soporta | Recompilar |
| 30 (Heterogeneous-Placement) | No hay Jetson ni Radxa accesibles | Hardware |
| 32 (1000 tareas sintéticas) | Requiere servir 6 modelos × 1000 tareas; no hay motores arrancados | Ejecución de horas con los GGUF |
| 14, 15, 17, 24, 25, 26, 27 | **Sí eran posibles** y no se hicieron | Tiempo de sesión; se declaran pendientes, no bloqueados |

**La distinción importa:** la última fila es trabajo pendiente, no un bloqueo. Presentarlo como
imposible sería mentir; hacerlo a medias sería peor.

---

## Decisión

**1. No se publica `v3.8.0`.**

La regla 7 del propio encargo lo manda: no se cumplen las cuatro condiciones de volumen (1
implementado de 8, 1 uso NCM de 4, 0 papers, 1 invención de 4). Un tag con esas cifras sería un
release que miente sobre lo que entrega.

**2. El trabajo se queda en `main` con sus mediciones.**

El codificador aritmético y la medición de la NCM **existen, funcionan y están medidos**. Que no
alcancen para un release no los invalida: `v3.9.0` puede recogerlos.

**3. La línea «otra señal de entrada» se cierra.**

Tres señales, tres fracasos al convertirlas en política. El próximo intento no debe buscar una cuarta
señal: debe resolver **qué célula acierta**, y eso vuelve a señalar al juez de contención de palabras
clave como primer trabajo.

## Condición de reapertura

1. **Juez nuevo.** Si la puntuación deja de premiar la longitud, el delta por célula puede tener señal
   y la pregunta «¿a quién se lo paso?» vuelve a ser medible.
2. **Acceso al KV cache o a los logits** por una vía distinta de la API HTTP (tickets 8, 19, 20, 28).
3. **Hardware heterogéneo disponible** (ticket 30).

## Lo que este ADR se niega a decir

- **No dice que la NCM no sirva.** Sirve como modelo de entropía, y con +22,9 % medido. Lo que no
  sirve es como señal de dificultad.
- **No dice que la longitud sea inútil.** Predice el fallo mejor que nada. Lo que no hace es decir a
  quién pasar la tarea.
- **No convierte 34 tickets en «casi 34».** Se hicieron 4 con medición y se documentan los demás con
  su motivo. Un recuento honesto es más útil que uno inflado.
