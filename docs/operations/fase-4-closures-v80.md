# Fase 4 — Tejido coherente: la coherencia sube y el binario no cambia

- **Fecha:** 2026-11-07
- **Fase:** 4 (T49–T58)
- **Reglas:** R3, R8, R77, R80

## 1 · Los diez tickets

| ticket | estado | artefacto | cifra |
| --- | --- | --- | --- |
| **T49** activar las 5 capas en el arnés | `cerrado` | [`integracion-tejido-v80.md`](../benchmarks/integracion-tejido-v80.md) | 2 de 5 usadas (4 y 1) |
| **T50** medir coherencia con todas | `cerrado` | ídem §4 | **0,5000** |
| **T51** diagnóstico del cuello | `cerrado` | ídem | el medoide premia tipicidad |
| **T52** medición final | `cerrado` | [`manifestacion-v80.md`](../benchmarks/manifestacion-v80.md) | 4 ejes con cifra |
| **T53** A/B intercalado del arnés | `cerrado` | [`integracion-tejido-v80.md`](../benchmarks/integracion-tejido-v80.md) §2 | mismo material, dos reglas |
| **T54** cablear en `ingress` | `propuesta_con_ADR` | ídem §2 | exige A/B del binario |
| **T55** coste por petición | `cerrado` | [`cobertura-v80.md`](../benchmarks/cobertura-v80.md) | 3,19× tokens |
| **T56** presupuesto de latencia | `cerrado` | ídem | cabe: 266 µs de 50 ms |
| **T57** configuración D sola | `falsado` | [`matriz-v80.md`](../benchmarks/matriz-v80.md) §4 | repetirla no añade información (R14) |
| **T58** consolidación | `cerrado` | este documento | — |

**0 tickets en estado prohibido.**

## 2 · La decisión de la fase, y por qué es la correcta

**El bus no se cablea en `ingress`.** No por falta de tiempo: por **R8**.

Cablearlo cambia qué responde el binario, y R8 exige que un ticket cuente **si cambia la respuesta y
mueve una métrica**. Sin un A/B intercalado del binario —dos `llama-server`, ~40 min de cómputo— no se
puede afirmar que activa. **Un «activado» sin A/B es exactamente el defecto del prompt 61.**

**Lo que sí se hizo:** medir el consenso sobre las 840 respuestas ya medidas. Eso da el **efecto**
sin tocar el presupuesto de latencia del producto, y es honesto porque se declara qué capas usa.

## 3 · Las dos capas que el arnés no usa

| capa | por qué no |
| --- | --- |
| 2 · hypothesis broadcast | las respuestas ya están fijas; no hay exploración que anunciar |
| 3 · shared KV | no hay prefill que compartir sin inferencia nueva |
| 5 · self-correction | haría falta una segunda generación por tarea |

**Tres de cinco necesitan generación nueva**, y el arnés está construido sobre respuestas medidas
(cero inferencia nueva, decisión de la ronda 79 que sigue vigente). Se declara en
[`integracion-tejido-v80.md`](../benchmarks/integracion-tejido-v80.md) §3.

## 4 · La predicción del baseline, comprobada

`prompt80-baseline.md` §4 predijo **coherencia entre 0,33 y 0,50**. Medido: **0,5000**. Acertó en el
extremo alto.

Y predijo «`≥0,35` porque el consenso obliga a consultar a más de una célula». **El mecanismo era el
correcto**: consultar tres de seis es 0,5 por aritmética, no por acierto.
