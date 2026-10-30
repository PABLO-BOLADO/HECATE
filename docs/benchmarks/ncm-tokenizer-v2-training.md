# Entrenamiento del tokenizador de subpalabras (v2)

> Ticket 3 del prompt 44, con la corrección de diseño de
> [`docs/research/04-subword-tokenizer.md`](../research/04-subword-tokenizer.md) §4: **no hay VQ
> sobre las subpalabras**. El vocabulario hace de libro de códigos.
>
> Reproduce: `python scripts/train-ncm-tokenizer.py`

## 1. Corpus

| | |
| --- | --- |
| Documentos | 114 (`README.md` + todo `docs/**/*.md`) |
| Reparto | 92 entrenamiento / 22 validación, **por documento** |
| Bytes de entrenamiento | **856 973** |
| Bytes de validación | **187 846** |

El prompt pedía «mínimo 1 MB de texto». El repositorio tiene **857 KB** útiles. No se ha rellenado
con texto sintético ni con el propio código fuente: se mide con lo que hay y se declara la
diferencia, porque inventar corpus para alcanzar un umbral convertiría el umbral en la variable.

El corte es **por documento** y alternando, no por línea: partir por línea filtraría contexto entre
los dos lados y la validación dejaría de ser texto no visto.

## 2. Resultado

| Métrica | Valor |
| --- | --- |
| Vocabulario pedido | 4 096 |
| **Vocabulario efectivo** | **4 096** (3 840 fusiones) |
| Bytes por token · entrenamiento | **2,29** |
| Bytes por token · validación | **2,24** |
| Tokens · entrenamiento | 373 650 |
| Tokens · validación | 83 959 |
| Entradas del vocabulario usadas | 3 860 de 4 096 |
| Tiempo de entrenamiento | 120 s |
| **Decodificación exacta en todo el corpus** | **sí** |

Las dos últimas filas son las que importan:

- **3 860 de 4 096 entradas se usan.** No hay un vocabulario inflado con fusiones muertas que
  parezcan capacidad y no lo sean.
- **`decode(encode(x)) == x` para los 114 documentos completos.** Es la propiedad que sostiene todo
  el cambio: con subpalabras, decodificar es una búsqueda en tabla, así que no hay pérdida de
  códec y la pregunta pasa a ser la precisión de la cabeza. Hay un test por cada caso raro (emoji,
  acentos, espacios dobles, tabuladores, texto fuera del corpus).

## 3. Comparación con la unidad anterior

| | Byte (`frame_dim=16`) | Subpalabra (v2) |
| --- | --- | --- |
| Unidades distintas / unidades | 43 163 de 43 980 (**98,1 %**) | 3 860 en uso |
| Bytes por unidad | 16 | **2,29** |
| ¿Objetivo repetido? | mediana **1** | mediana **43** |
| Objetivo de holdout ya visto | **1,04 %** | **100 %** |
| Pérdida del códec | sí | **ninguna** (tabla) |

No es que el vocabulario sea «más grande»: es que **se repite**. La columna de la derecha de
`docs/audit/ncm-vs-spec.md` §3.3 ya anticipaba estas cifras; aquí están con el tokenizador real y
sobre el corpus real.

## 4. Artefacto

`data/ncm-tokenizer-v2/subword.json` — 172 KB, **no versionado**.

Va en `.gitignore` siguiendo la convención que la propia sección «Artefactos HECATE» declara: los
vocabularios no se versionan. Se regenera en 120 s con el script, y las cifras que produce sí están
versionadas en este documento. Versionar el JSON añadiría 172 KB de derivado sin aportar nada que
no esté aquí.
