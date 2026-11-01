# ADR 0037 · La release de la NCM: dos hipótesis aguantan, cinco se falsan

> Lectura obligatoria antes de etiquetar `v3.8.0-rc1`. Si este documento contradice a un informe de
> benchmarks, gana el informe y hay que corregir este documento.

- **Estado:** aceptado
- **Fecha:** 2026-11-01
- **Sustituye a:** nada. Recoge lo que el prompt 59 midió sobre la NCM.
- **Puerta asociada:** `scripts/check-release-gate.py`, paso 20 de `verify.sh`.

---

## El contexto

El prompt 58 dejó siete tickets abiertos sobre la NCM y una premisa sin comprobar: que los empates
del juez bloqueaban la captura de margen. El prompt 59 puso esa deuda en el camino crítico y exigió
que cada ticket o produjera una cifra o falsara la hipótesis con una.

Once tickets después, la respuesta es que **la NCM es un compresor de bytes y nada más**. Se
publica así porque las cinco falsaciones son tan informativas como las dos confirmaciones.

## Las dos que aguantan

| Uso | Cifra | Umbral | Condición |
| --- | ---: | ---: | --- |
| **Federada**: el residuo de rango entre nodos | **60,45 %** de ahorro | 30 % | el receptor ya tiene el fragmento |
| **Tokenizador de código** guiado por la predicción | **−40,31 %** de tokens | 25 % | sin pérdida, tope de 8 posiciones por grupo |

Las dos comparten la misma condición y por eso se creen: **el modelo no viaja o ya está cargado**. En
cuanto hay que pagarlo, las dos dejan de compensar — 595,7 paquetes para amortizarlo en el caso
federado, 6,2 MB de código en el caso del tokenizador. Ninguna de las dos se vende como gratuita.

## Las cinco que se falsan

| Uso | Cifra | Por qué falla |
| --- | ---: | --- |
| NCM por categoría | +0,65 % | el modelo ya sabe lo que la categoría sabe: se entrenó con estos documentos |
| Residuo con xor | +0,51 % | los ids de un BPE son etiquetas arbitrarias; el xor de dos etiquetas es tan grande como la etiqueta |
| Residuo con rango | +5,88 % | mejor codificador, misma conclusión: el acierto del 37,1 % no cubre el tamaño de los fallos |
| Perplejidad como gauge | r = −0,0656 | mide rareza del texto, no dificultad de la tarea |
| ComprExIT | 37,06 % → 20,29 % | un estado oculto es 64× un id; comprimir 4× obliga a perder el 96 % de las posiciones |

## Las dos decisiones que este ADR fija

### 1. Un resultado negativo se publica con su cifra y con su defecto

Los cinco módulos falsados se quedan en el repositorio con sus tests (16 + 19 + 10 + 13 + 11 + 9). No
es acumulación: el ticket 12 (router de sorpresa) necesita el gauge **con la referencia calibrada**,
y esa necesidad sólo se sabe porque el ticket 9 midió que la actual satura en 0 de 140 tareas.

### 2. Un defecto de medición es tan grave como un defecto de código

El ticket 10 publicó primero **41,70 %** con 4× de reducción, es decir «la hipótesis se cumple».
Era falso: la medición evaluaba los logits de la secuencia **completa** en menos posiciones, así que
la precisión no podía bajar. Corregido —reejecutando el modelo sobre el contexto submuestreado— la
cifra real es **20,29 %**.

De ahí la regla que queda: **toda medición que afirme «no se degrada» tiene que reejecutar el
sistema con la degradación aplicada**. Y todo informe con una afirmación así lleva un test que exija
que la cifra **baje**. `test_la_precision_cae_al_cortar_el_contexto` es el primero; no debe ser el
único.

## El veredicto de volumen

**Fase 0: 4/4. Fase 1: 7/7. Total: 11/33.**

- `v3.8.0-rc1` — **autorizado** por la primera condición de la regla.
- `v3.8.0` — **no autorizado**: exige ≥19/33 y hay 11.
- «No release» — **no aplica**: la Fase 0 no falló en ningún ticket.

El tag no se ha creado. Ejecutarlo exige la cadena de siete ficheros descrita en
`docs/operations/volume-verdict-v38.md`: un tag sobre un árbol que no verifica es el fallo que
`scripts/tag-release.sh` existe para impedir.

## Consecuencias

- **Lo que se puede citar:** 60,45 %, −40,31 %, 2,731 bits/byte. Cada una con su manifiesto: las
  dos primeras sobre `examples/ncm-test-manifest.txt`, la tercera también, con su huella en
  `examples/ncm-entropy.json`; la del tokenizador sobre `examples/ncm-code-manifest.txt`.
- **Lo que no se puede citar:** ningún uso de la NCM como extractor de dificultad, contexto
  comprimido o clasificador. Está medido y no funciona.
- **Lo que queda por hacer si alguien retoma esto:** calibrar la referencia del gauge (ticket 12 lo
  necesita), escribir el decodificador de la variante relajada (convierte 69,38 % en utilizable) y
  medir el coste en CPU del federado (596 decodificaciones por paquete no son gratis).
