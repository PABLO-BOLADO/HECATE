# Cierre de la fase 4 · los dos ataques al cuello · T52

> **Qué cierra.** La fase 4 pedía atacar el cuello del eje de capacidad. Se atacó **dos veces**, con
> dos palancas distintas, y **ninguna sube el eje**. Las dos están medidas y declaradas: un ataque que
> falla con cifra es un resultado, no un hueco.

## 1 · Los seis tickets

| ticket | qué pedía | artefacto | estado |
| --- | --- | --- | --- |
| T47 | diagnóstico del cuello | [`cuello-capacidad-v82.md`](cuello-capacidad-v82.md) | `cerrado` |
| T48 | atacar el cuello #1: composición por nicho | [`composicion-nicho-v82.md`](../benchmarks/composicion-nicho-v82.md) | **`falsado`** |
| T49 | atacar el cuello #2: cascada adaptativa | [`cascada-v82.md`](../benchmarks/cascada-v82.md) | **`falsado`** |
| T50 | re-medir el eje capacidad | [`eje-capacidad-v82-final.md`](../benchmarks/eje-capacidad-v82-final.md) | `cerrado` |
| T51 | A/B intercalado del ataque | las dos reglas, en la misma pasada, en los dos scripts | `cerrado` |
| T52 | consolidar la fase | este documento | `cerrado` |

**`falsado` es un estado válido de R51**: la hipótesis no se cumplió y **hay una medición que lo
demuestra**. Lo que no es válido es `casi_hecho`.

## 2 · Ataque 1 · composición por nicho — `artefacto`

| banco | A voto plano | B nicho | delta |
| --- | ---: | ---: | ---: |
| ciego 1 | 0,4444 (4 / 5) | *1,0000* (1 / 0) | **inválido** |
| ciego 2 | 0,5714 (8 / 6) | 0,5714 (8 / 6) | 0,0000 |

**`solo_router = 0` es la firma del oráculo.** No había oráculo: había **identidad**. El `Specialist` de
`codigo` y `matematicas` es `llama-3.2-3b`, que es también la célula de mejor nota global —la que el
router elige—, así que componer por nicho en esas dos categorías es copiar al router.

**El script detecta la firma y cambia el desenlace a `artefacto`** en vez de publicar el 1,0000 como
mejora. Esa guarda es el resultado más útil del ticket.

## 3 · Ataque 2 · cascada adaptativa — `fragil`

| banco | aciertos A → B | tokens A → B | cobertura A → B |
| --- | --- | --- | --- |
| ciego 1 | 41 → **42** | 7 461 → **3 233** (−57 %) | 5,50 → **12,99** |
| ciego 2 | 17 → **15** | 5 598 → **2 572** (−54 %) | 3,04 → **5,83** |

**Ahorra más de la mitad del cómputo en los dos bancos y pierde 2 aciertos en uno.** El criterio,
declarado antes de medir: `efecto real` solo si baja tokens en los dos **sin perder aciertos en
ninguno**. Uno de dos → `fragil`.

**Y el umbral de confianza no filtró:** la cascada se quedó con la primera célula en **79 de 80** y
**60 de 60** tareas. O sea que lo medido no es «decidir cuándo consultar» sino «usar solo la mejor
célula», que es el router con otro nombre.

> **El tejido paga 4 228 tokens de más en el banco 1 para ganar 1 acierto, y 3 026 en el banco 2 para
> perder 2.** El coste de la coordinación no está comprando aciertos.

## 4 · Por qué fallaron los dos, en una frase

> **La coordinación no compone porque el pool no está especializado.** Componer por nicho exige un
> nicho que no sea el global —no lo hay—; ahorrar consultas exige saber cuándo una célula acierta —no
> se sabe, porque la confianza declarada no distingue acertar de no acertar.

**Los dos fallos apuntan al mismo sitio:** falta un `Specialist` con nicho propio y falta calibración
por célula. Eso es la ronda 83.

## 5 · Lo que sí se ganó

| hallazgo | cifra |
| --- | --- |
| la cobertura por unidad de cómputo **puede** llegar a la del router | 12,99 contra 13,07 · 5,83 contra 5,83 |
| el coste de la coordinación, medido por primera vez | 4 228 y 3 026 tokens para +1 y −2 aciertos |
| el pool no tiene un nicho que no sea el global | 2 `Specialist`, los dos en la célula de mejor nota |
| la confianza declarada no filtra | 79 de 80 y 60 de 60 pasan el umbral de 0,50 |
| una guarda nueva contra la firma del oráculo | `sospecha_oraculo` en `measure-composicion-v82.py` |

## 6 · Lo que la fase 4 **no** hace

- **No sube el eje.** Se intentó dos veces y las dos están publicadas.
- **No elige el umbral después de ver la cifra.** El `0,50` está en el script antes de la primera
  ejecución.
- **No cambia el pool.** Eso cuesta 16 h y es la ronda siguiente; el diagnóstico que lo justifica
  está en [`cuello-capacidad-v82.md`](cuello-capacidad-v82.md) §3.
- **No cierra la línea.** R82.

## 7 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-composicion-v82.py    # ataque 1 · artefacto
.venv/Scripts/python.exe scripts/measure-cascada-v82.py        # ataque 2 · fragil
```
