# 13 · Matriz de prioridad

> **Recreado en el prompt 56.** Como `12-technology-inventory.md`, este fichero no existía.
> Se deriva del inventario y de los números ya publicados; no introduce mediciones nuevas.

## El criterio, antes de la tabla

Priorizar por «impacto esperado» es cómo se acaba construyendo lo divertido en vez de lo
necesario. Aquí el criterio tiene tres preguntas, en este orden:

1. **¿Desbloquea a otros?** Un elemento que abre cinco tickets va antes que uno que resuelve uno.
2. **¿Se puede medir hoy?** Lo que necesita hardware o una descarga que no cabe va después.
3. **¿Cuánto cuesta?** En tickets, no en líneas.

Y una regla que viene del ADR 0032 y pesa más que las tres: **mientras el juez esté sesgado,
ningún resultado de calidad es válido.** Por eso el juez va primero aunque no sea lo más vistoso.

## La matriz

| Prioridad | Elemento | Desbloquea | Coste | Estado | Por qué aquí |
| ---: | --- | --- | --- | --- | --- |
| **1** | Juez de calidad sin sesgo de longitud | Todo resultado de enrutado y de calidad | Alto | Bloqueado por trabajo | Es la raíz. El ADR 0032 lo declara cuello de botella; medir encima de él es medir el juez |
| **2** | Acceso a logits / estados ocultos / KV | 11 tickets | Hecho | **Implementado** | Ya está: 3 señales por pasada, 7 tests |
| **3** | MLA y FP8 en el KV | Compresión de contexto y KV | Medio | Medido | 84,4 % y 75 % de ahorro; falta medir si cambia decisiones |
| **4** | NCM sobre el KV cache | Un uso nuevo del NCM | Medio | Aplazado | Depende de 2 y 3, ya disponibles |
| **5** | Compresión de contexto con NCM | Memoria por sesión | Medio | Aplazado | Depende de 2 |
| **6** | Cascada conformal por categoría | Precisión de escalado | Bajo | Implementado | Ya da 76,5 % frente a 66,7 % |
| **7** | Política de reparto con fallback | Nada mientras no capture margen | Bajo | Implementado, **0,0 %** | Se construyó y no captura. Sigue por disciplina, no por resultado |
| **8** | NCM como compresor de bytes | Nada más del NCM | Bajo | Implementado | +22,9 % sobre bz2; es el único uso del NCM que ganó |
| **9** | `bfloat16` como precisión de trabajo | Que quepan varias células | Bajo | Implementado | 3,85× más rápido; el coste es 0,1891 de error en el logit |
| **10** | Skill-MoE | Enrutado por especialista | Medio | Implementado | Funciona; su valor depende del juez |
| **11** | Telomerase (fusión de adaptadores) | Crecimiento | Alto | Implementado | Informe por fusión, no promedio |
| **12** | Free-threading | Nada aún | Alto | Aplazado | Falta una razón medida |
| **13** | QUIC | Nada | Alto | **Medido-rechazado** | El bloqueo de cola no existía |
| **14** | TensorRT-LLM | Nada | Alto | **Medido-rechazado** | El motivo no es técnico |

## Lo que la matriz deja fuera, y por qué

- **Ontología pluricelular**: revertida tras tres mediciones (ADR 0026.ter). No vuelve sin una
  cuarta medición que la contradiga, y no hay motivo para hacerla.
- **NCM como orquestador**: perdió frente a un LLM en su propia tarea (ADR 0024). Su sitio es
  comprimir bytes.
- **Cuatro modos de operación**: eran tres estados y una transición (ADR 0023).

Estas tres están fuera **porque se midieron y perdieron**. Volver a intentarlas sin un dato
nuevo sería repetir el trabajo con la esperanza de otro resultado.

## La observación incómoda de esta matriz

Las filas 1 y 2 pesan más que las otras doce juntas, y la 1 no está hecha. Es decir: **la
prioridad número uno del proyecto lleva tres versiones sin resolverse**, mientras se han
completado con éxito las filas 6, 7, 8 y 9 — todas baratas, todas medibles, todas cómodas.

El inventario lo dice con más crudeza: 36 filas, 2 bloqueadas, y una de ellas es la que decide
si las otras 34 significan algo.

Nombrar ese patrón es el objetivo de este documento. Corregirlo es la fase B.
