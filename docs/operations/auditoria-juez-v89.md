# La etiqueta humana del juez (T68, R125) · el hueco sigue

> **R125: la etiqueta humana no la pone el sistema.** Las 21 filas siguen **vacías**, y un hueco
> declarado no es un cero: es un hueco. Publicar `0,00` de concordancia donde no hay ninguna etiqueta
> sería inventar la cifra más favorable al sistema.

## 1 · El estado, con su cifra

| campo | valor |
| --- | ---: |
| filas de la hoja ciega | **21** |
| etiquetadas por una persona | **0** |
| `quien_etiqueta` en el artefacto | `<nombre de la persona>` — **sin rellenar** |
| κ de Cohen | **no calculable** (necesita dos jueces sobre las mismas filas) |
| decisión del juez | **no se adopta ni se retira con esta evidencia** |

**El campo `etiqueta` está vacío en las 21 filas.** El recuento de «sin etiqueta» da 0 porque el
criterio cuenta cadenas ausentes, y aquí la cadena existe vacía — que es peor: **parece contestada**.
Es el defecto del instrumento que hay que arreglar antes de pedirle nada a nadie: un campo vacío que
se lee como cumplimentado.

## 2 · Por qué el sistema no puede rellenarlo

R125 lo dice desde la ronda 84 y la ronda 87 lo encontró incumplido: **la etiqueta la pone una
persona**. Si el sistema pudiera etiquetar la corrección del juez, el juez se estaría evaluando con su
propia salida, y la concordancia sería 1,00 por construcción.

**Lo que el sistema sí hace**, y está hecho desde la ronda 88:

- entregar la **hoja ciega** (`examples/juez-etiquetas-v88.json`), sin la respuesta del juez a la
  vista, para que la persona no pueda anclarse;
- entregar el **ingestor** que convierte las 21 etiquetas en κ de Cohen;
- declarar el hueco en cada documento que lo toca, en vez de omitirlo.

## 3 · El coste de cerrarlo, declarado

| campo | valor |
| --- | --- |
| filas | 21 |
| tiempo estimado | **15 minutos** |
| quién | **el titular** (dueño nombrado, R26) |
| criterio de cierre | κ calculado y ≥ 0,40, o la decisión escrita de **no** adoptar el juez |

**No se cierra en esta ronda porque no hay persona disponible para hacerlo**, no porque falte
herramienta. Se declara como hueco abierto con dueño y criterio, que es lo que R51 y R125 permiten; lo
que no permiten es **rellenarlo**.

## 4 · Qué NO se hace

1. **No se etiqueta desde el sistema.** Sería un oráculo y R125 lo prohíbe.
2. **No se publica `κ = 0,00`** como si fuera una medición. No hay dos conjuntos de etiquetas que
   comparar.
3. **No se omite la fila.** El hueco se nombra en este documento y en el acta de la fase 5.
4. **No se mueve el umbral de κ ≥ 0,40.** R71 y R84 siguen intactos.

## 5 · Reproducir el estado

```bash
.venv/Scripts/python.exe -c "import json; d=json.load(open('examples/juez-etiquetas-v88.json',encoding='utf-8')); print(sum(1 for f in d['etiquetas'] if not f.get('etiqueta')), 'de', len(d['etiquetas']), 'vacias')"
```
