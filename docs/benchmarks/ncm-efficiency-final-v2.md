# Consolidación de la NCM: qué uso gana, qué uso pierde, y qué no se llegó a medir

> Ticket 11 del prompt 59. Una tabla, una decisión por uso. Sin adornos: **un uso gana, tres pierden,
> y tres no se midieron**.

## La tabla

| Uso | Métrica | Baseline | NCM | Δ | Decisión |
| --- | --- | ---: | ---: | ---: | --- |
| **Compresor de bytes** (modelo de entropía + aritmético) | bits/byte sobre `examples/ncm-test-manifest.txt` | bz2 **3,493** | **2,717** | **+22,2 %** | **SE QUEDA.** Es la única victoria, y es la que el ADR 0025 dejó abierta |
| Modelo de entropía por categoría | bits/byte, λ barrido | 2,717 (λ=0) | 2,713 (λ=0,10) | +0,65 % | **FALSADO.** Umbral 10 %. La curva tiene máximo interior: el prior estorba pasado λ=0,10 |
| Residuo de la predicción + zstd | bytes frente a los ids | 51 958 | 48 903 (rango) | +5,88 % | **FALSADO.** Umbral 20 %. El acierto del 37,1 % no basta porque los fallos son enormes |
| Residuo con XOR | bytes frente a los ids | 51 958 | 51 694 | +0,51 % | **FALSADO, y peor codificador.** Los ids de un BPE son etiquetas arbitrarias |
| Perplejidad como gauge de dificultad | r con la dificultad observada | 0 | **−0,0656** | nulo | **FALSADO.** Mide rareza de texto, no dificultad. Detecta registro (AUC 0,94) |
| Normalizador de la perplejidad | tareas con valor < 1,0 | — | **0 de 140** | — | **DEFECTO.** La referencia 16 satura: la característica es constante |
| NCM federado entre nodos | tráfico | — | — | — | **NO MEDIDO** (ticket 7) |
| Tokenizador NCM para código | tokens por documento | — | — | — | **NO MEDIDO** (ticket 8) |
| NCM-ComprExIT para contexto | reducción de contexto | — | — | — | **NO MEDIDO** (ticket 10) |

## Lo que la tabla dice de un vistazo

**La NCM es un compresor de bytes, y sólo eso.** Ese uso gana por un margen grande y reproducido: los
2,717 bits/byte del ticket 9 frente a los 3,493 de bz2, medidos sobre 16 documentos congelados y con
el SHA-256 de cada uno registrado.

Los **cuatro intentos de hacer algo más** con ella fallan, y fallan **por razones distintas**, que es
lo que hace la tabla útil:

1. **Por categoría** falla porque el modelo ya sabe lo que la categoría sabe — se entrenó con estos
   documentos.
2. **Por residuo** falla porque el acierto no es la magnitud que importa; el tamaño de los fallos sí.
3. **Por perplejidad** falla porque la perplejidad mide rareza del texto, no dificultad de la tarea.
4. **El normalizador** es un defecto de escala, no de idea: la referencia se eligió con el
   vocabulario uniforme en mente y no con el modelo real.

## Las tres que no se midieron, y por qué se dice

Los tickets 7 (federado), 8 (tokenizador para código) y 10 (ComprExIT) **no se implementaron**. No es
que se midieran y perdieran: no hay código ni cifra.

El prompt 59 permite cerrar un ticket «implementando, falsando con medición, o retirándolo y
sustituyéndolo». Estos tres **no se cierran**. Quedan abiertos y nombrados, que es distinto de
cerrarlos con un «no aplica».

**Consecuencia directa para la regla de volumen:** la Fase 1 queda en **4 de 7** (tickets 5, 6, 9 y
11), no en 7 de 7. Sin la Fase 1 completa, la regla del prompt **no autoriza `v3.8.0-rc1`**. Se
documenta en `docs/operations/volume-verdict-v38.md`.

## Lo que se conserva aunque pierda

Los cuatro módulos falsados se quedan en el repositorio con sus tests:

- `python/hecate/ncm_entropy/category.py` (16 tests) — el prior por categoría, con el barrido de λ.
- `python/hecate/ncm_entropy/residual.py` (19 tests) — las dos codificaciones del residuo.
- `python/hecate/ncm_entropy/difficulty.py` (10 tests) — la perplejidad y su normalizador.

Un resultado negativo con su número es más útil que la ausencia del resultado: la siguiente persona
que tenga la misma idea encontrará aquí que ya se midió, cuánto dio y por qué no funcionó. El ticket
12 (NCM-Surprise-Router) necesita además el gauge con la referencia **calibrada**, que es justo lo
que el ticket 9 descubrió que falta.

## Lo que sigue abierto, con nombre

| Frente | Por qué no se cerró | Qué haría falta |
| --- | --- | --- |
| Federado (ticket 7) | no implementado | dos nodos en `mesh-net-emulator` y el residual ya codificado |
| Tokenizador de código (ticket 8) | no implementado | agrupar bytes por chunks según la predicción y medir tokens/documento |
| ComprExIT (ticket 10) | no implementado | hidden states como extractor; los valores son continuos, así que el problema del XOR de etiquetas no aparece |
| Referencia del gauge | defecto medido | calibrar contra este corpus, no contra el vocabulario uniforme |
