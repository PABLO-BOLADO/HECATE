# El juez de tres componentes

> **Por qué existe:** un juez que solo mide **acuerdo** confunde acuerdo con **corrección**. Y no
> solo mide mal: **oculta estructura**. El pool de la ronda 81 pasó de 1 a 2 `Specialist` sin cambiar
> de modelos cuando el juez empezó a distinguirlos.
>
> [ADR 0113](../adr/0113-multi-component-judge.md) (R84) · `python/hecate/runtime/task_judge.py`

## 1 · Los pesos, que son una decisión

```python
PESOS = {"correccion": 0.4, "razonamiento": 0.4, "calibracion": 0.2}
UMBRAL_CORRECTA = 0.70
```

| componente | peso | por qué ese peso |
| --- | ---: | --- |
| **corrección** | 0,40 | es lo que se quiere medir, y no puede pasar de la mitad sin que el razonamiento deje de contar |
| **razonamiento** | 0,40 | con el 60/40 el razonamiento sería un desempate; con el 40/40 es la mitad del juicio |
| **calibración** | 0,20 | mide si la confianza declarada se corresponde con el acierto: importa, y no es lo mismo que acertar |

**40 / 40 / 20 y no 60 / 30 / 10.** Con 60/30/10, una célula que acierta por coincidencia de texto y
razona mal seguiría ganando, que es exactamente el defecto que el juez viene a corregir.

## 2 · Corrección · tres vías y una declarada

`task_judge_components/correccion.py`

```
exacta → contención → palabras clave → coseno (DECLARADO)
```

| vía | cuándo | qué garantiza |
| --- | --- | --- |
| `exacta` | la referencia está en el texto | 1,0, sin discusión |
| `contención` | el texto está en la referencia | 0,85 · respuesta recortada pero correcta |
| `palabras clave` | coinciden los términos de la referencia | proporción de cubiertos |
| `coseno` | no hay referencia | **se declara** como la vía usada |

La cuarta vía **se declara en el artefacto** (`via: "coseno"`). Un juez que cae a similitud de
embeddings sin decirlo está midiendo otra cosa y el número parece el mismo.

## 3 · Razonamiento · estructura y no relleno

`task_judge_components/razonamiento.py`

Tres señales:

1. **estructura** — pasos numerados, conectores causales, orden.
2. **cierre** — la respuesta final aparece y **coincide** con lo que los pasos producen.
3. **consistencia numérica** — los números del texto son coherentes entre sí.

Y una penalización explícita al **relleno**: frases que suenan a razonamiento y no añaden un paso.
Sin esa penalización, el componente premia escribir más.

## 4 · Calibración · ECE en 10 tramos

`task_judge_components/calibracion.py`

```python
TRAMOS = 10
```

Compara la confianza declarada con el acierto observado en cada tramo. Una célula que dice «0,9» y
acierta el 60 % no es una célula segura: es una célula **mal calibrada**, y el 0,9 no vale lo mismo
que el 0,9 de una que acierta el 90 %.

## 5 · El resultado, que es un cambio de ranking

| célula | juez 1 componente | juez 3 componentes |
| --- | ---: | ---: |
| `llama-3.2-3b` | 0,1457 | **0,7530** |
| `qwen2.5-3b` | **0,3716** | 0,6946 |

**El primer puesto cambia de manos.** Un juez más blando subiría todas las notas y **dejaría el orden
igual**; que el orden cambie significa que el juez viejo era **insensible a algo que importa**.

Detalle: [`../benchmarks/juez-comparacion-v81.md`](../benchmarks/juez-comparacion-v81.md).

## 6 · Lo que el juez nuevo **no** es

- **No es un juez de corrección objetiva.** El componente de corrección usa referencia; sin ella, cae
  a coseno y lo declara.
- **No está validado contra juicio humano.** No hay etiquetas humanas en este proyecto, y por tanto el
  juez se compara **contra otro juez**, no contra la verdad.
- **No mide composición.** Mide el resultado, no si el tejido llegó a él componiendo o votando. Eso lo
  dice el eje de capacidad.

## 7 · Cómo se comprueba

```bash
.venv/Scripts/python.exe scripts/measure-judge-v81.py
jq '{ranking_cambia, p_valor_diferencia}' examples/judge-v81.json
.venv/Scripts/python.exe -m pytest tests/python -k judge -q
```
