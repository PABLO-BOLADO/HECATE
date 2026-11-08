# El juez de tres componentes · el ranking **cambia**

> **Cifra:** el ranking de las seis células **cambia** al pasar del juez de una componente al de
> tres. Y la diferencia es significativa con `p = 0,0`.
>
> Fuente: `examples/judge-v81.json` · [ADR 0113](../../adr/0113-multi-component-judge.md) (R84).

## 1 · Las dos varas

| | juez `v4.3.0` | juez `v81` |
| --- | --- | --- |
| corrección | 1,0 | **0,40** |
| razonamiento | — | **0,40** |
| calibración | — | **0,20** |
| umbral de correcta | 0,70 | 0,70 |

El de una componente solo miraba **si el texto coincide**. El de tres mira además **cómo está
razonado** y **si la confianza declarada se corresponde con el acierto**.

## 2 · El ranking, lado a lado

| célula | nota `v4.3.0` | nota `v81` | puesto antes | puesto ahora |
| --- | ---: | ---: | ---: | ---: |
| `llama-3.2-3b` | 0,1457 | **0,7530** | 2 | **1** |
| `qwen2.5-3b` | **0,3716** | 0,6946 | **1** | **2** |
| `qwen2.5-0.5b` | 0,1201 | 0,6616 | 3 | **3** |
| `qwen2.5-coder-0.5b` | 0,1160 | 0,6067 | 4 | 4 |
| `smollm2-360m` | 0,0952 | 0,5575 | 5 | 5 |
| `smollm2-135m` | 0,0319 | 0,3727 | 6 | 6 |

**El primer puesto cambia de manos.** `qwen2.5-3b` ganaba con el juez de una componente y pierde con
el de tres.

## 3 · Por qué esto importa más que la nota

Una nota que sube de 0,15 a 0,75 se puede leer como «el juez es más blando». **El ranking no.** Un
juez más blando sube todas las notas y **deja el orden igual**.

Que el orden cambie significa que el juez de una componente era **insensible a algo que importa**.
Y ese algo tiene nombre: `llama-3.2-3b` razona mejor y `qwen2.5-3b` acierta más por coincidencia de
texto. Con una sola componente, la coincidencia gana.

## 4 · La consecuencia sobre el pool

El cambio de ranking es lo que **revela el segundo `Specialist`**. Con el juez viejo, `qwen2.5-3b`
parecía la mejor célula y no se distinguía ningún nicho; con el nuevo, `llama-3.2-3b` domina
matemáticas y código y `qwen2.5-3b` conserva conocimiento.

**El pool pasó de 1 a 2 sin cambiar de modelos.** Eso es lo que R84 mide, y es un resultado del
instrumento, no del pool.

> **La trampa que esto evita:** si el juez solo midiera acuerdo, añadir modelos parecería la única
> forma de mejorar el pool. Traer algo más grande no arregla un instrumento insensible — solo lo hace
> más caro, y el candidato de 1,5B lo demuestra
> ([`candidatos-v81.md`](candidatos-v81.md)).

## 5 · La nota sobre el juez `v4.3.0`, que hay que declarar

La señal del juez mono-componente se reproduce con **Jaccard de tokens**, no con el modelo de
embeddings. Es su **señal principal**, no el juez de producción.

Se declara porque una comparación contra una copia no es una comparación contra el original. Podría
ocurrir que el juez real fuera sensible al razonamiento y esta comparación estuviera midiendo una
imitación. Lo que sí está probado es lo que importa para R84: **con una sola componente, el orden es
distinto.**

## 6 · Cómo se reproduce

```bash
.venv/Scripts/python.exe scripts/measure-judge-v81.py
jq '{ranking_cambia, p_valor_diferencia, medias_v43, medias_v81}' examples/judge-v81.json
```

`sources/hecate/runtime/task_judge.py` implementa los tres componentes:

| componente | qué mide | módulo |
| --- | --- | --- |
| corrección | exacta → contención → palabras clave → coseno **declarado** | `task_judge_components/correccion.py` |
| razonamiento | estructura, cierre, consistencia numérica; penaliza relleno | `task_judge_components/razonamiento.py` |
| calibración | ECE en 10 tramos | `task_judge_components/calibracion.py` |
