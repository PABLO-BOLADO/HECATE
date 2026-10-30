# Recuperación de bytes real de la NCM v2

> Ticket 6 del prompt 44. El diagnóstico del prompt 43 concluyó que, con subpalabras, la
> recuperación de bytes **es** la precisión top-1, porque `decode(id)` es una búsqueda en tabla.
> Aquí se comprueba con datos, y de paso se demuestra que la fórmula que el ticket pedía confirmar
> es falsa.
>
> Reproduce: `python scripts/evaluate-ncm-v2.py`

## 1. La fórmula del ticket es falsa

El ticket pedía confirmar:

$$\text{bytes\_recovered} \approx \text{top1} \times 3{,}23$$

**Medido: no.** Si `top1 = 100 %` diera `100 × 3,23 = 323 %` de bytes recuperados, que no significa
nada. La relación correcta es

$$\text{bytes}_{\%} = \frac{\sum_i L_i \cdot \mathbb{1}[\text{acierto}_i]}{\sum_i L_i} \approx \text{top1} \cdot \frac{\mathbb{E}[L \mid \text{acierto}]}{\mathbb{E}[L]}$$

es decir: **el porcentaje de bytes recuperados es aproximadamente el top-1**, ponderado por la
longitud de cada token. El factor 3,23 (bytes por token) está en el numerador **y** en el
denominador, así que se cancela. Multiplicarlo cuenta dos veces.

Medido en esta ejecución: bytes = top-1 × **0,476**, con 2,42 bytes por token. Aplicar la fórmula
del ticket habría dado **126,3 %**.

## 2. Resultado sobre 22 documentos no vistos

| | |
| --- | --- |
| Muestras | 22 documentos de validación, 120 tokens cada una |
| **Top-1 medio** | **39,11 %** |
| **Bytes recuperados medios** | **18,60 %** |
| Relación bytes / top-1 | **0,476** |
| Bytes por token medidos | 2,42 |

Por qué 0,476 y no ~1: se cuentan los bytes de los tokens acertados sobre los bytes totales. Los
aciertos se concentran en tokens **cortos y frecuentes** (espacio, salto de línea, `|`), que
aportan 1 byte cada uno, mientras los fallos caen en palabras largas que aportan 2–6 bytes. El
top-1 cuenta tokens; los bytes pesan por longitud, y no es lo mismo.

Ejemplos por documento:

| Documento | Top-1 | Bytes recuperados |
| --- | --- | --- |
| `docs/adr/0015-verdict-no-multiplexing.md` | 43,70 % | 19,44 % |
| `docs/adr/0010-free-threading-decision.md` | 42,86 % | 21,29 % |
| `docs/adr/0020-ncm-decision.md` | 42,02 % | 21,00 % |
| `docs/audit/lineage.md` | 39,50 % | 21,37 % |
| `README.md` | 8,40 % | 9,05 % |

El README sale mucho peor porque sufre el corte por documento de forma distinta: es el documento
del que menos contexto había en entrenamiento relativo a su estilo (tablas, badges, listas).

## 3. Generación libre

Con 8 tokens de prefijo y 30 generados:

```
referencia: '# HECATE\n\n[![License: MIT](https://img.shields.io/badge/license'
generado:   '# HECATE\n\n[![Request::default\n\n```\n\n###                   '
```

**Arranca bien y se desvía.** Los primeros tokens son correctos porque el prefijo los hace
predecibles; después el modelo deriva. Confirma lo que el experimento es: un predictor de un paso
con contexto limitado, no un generador. Se publica para que nadie lea el 39 % de top-1 como «puede
continuar texto».

## 4. ¿Llega al 30 % de bytes recuperados?

**No. 18,60 %.** Y aunque llegara, la cifra no significaría lo que el ticket suponía, por dos
razones que conviene tener juntas:

1. **La métrica bruta la alcanza un predictor constante.** El 35,44 % de los tokens son espacios;
   devolver siempre espacio da 34,81 % de top-1 sin aprender nada.
2. **El techo lo pone el fragmento congelado.** El transformer es aleatorio; sólo aprenden el
   embedding y la cabeza. Un clasificador lineal sobre una transformación fija puede extraer
   patrones locales, y de hecho extrae más que el unigram (10,49 % frente a 6,27 % sin espacio),
   pero no puede construir contexto.

## 5. Qué concluye

| Pregunta | Respuesta medida |
| --- | --- |
| ¿El códec pierde algo ahora? | **No.** 100 % de decodificación exacta; es una tabla |
| ¿La recuperación es el top-1? | **Sí, en concepto**; en bytes es top-1 × 0,476 por la longitud de los tokens |
| ¿Supera la cabeza al unigram? | **Sí**, 10,49 % frente a 6,27 % (sin el token espacio) |
| ¿Llega al 30 % de bytes? | **No**, 18,60 % |
| ¿Puede la NCM generar lenguaje? | **Este experimento no lo demuestra**: falta entrenar el fragmento |

El cambio de unidad hizo su trabajo: el objetivo pasó de no repetirse (1,04 % de tuplos vistos) a
ser aprendible, y la cabeza aprende algo real por encima de la línea base. Lo que no hizo, porque no
era su cometido, es darle al sistema un transformador que sepa algo. Eso es lo siguiente, y ahora
es una pregunta con instrumento: `top1_sin_espacio` sobre validación, con el mismo corte y la misma
semilla.
