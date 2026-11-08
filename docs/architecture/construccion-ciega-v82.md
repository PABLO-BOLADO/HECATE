# Protocolo de construcción ciega · ronda 82, fase 2

> **T21.** Este documento fija **cómo se construye un banco ciego** para que la ceguera sea una
> propiedad verificable y no una afirmación. Lo aplica
> `scripts/build-blind-banks-phase2-v82.py`, y `--check` reconstruye el sello para demostrarlo.

## 1 · Los tres sellos, de menos a más ciego

No todas las cegueras son iguales, y confundirlas es cómo se publica una cifra que no prueba nada.

| grado | respecto a la **selección** | respecto a la **generación** | qué se puede afirmar |
| --- | --- | --- | --- |
| **parcial** | ciego | **no** | «no elegí las tareas mirando el resultado» |
| **completa** | ciego | **ciego** | «ni las tareas ni las respuestas existían cuando sellé» |
| **nula** | no | no | nada; es una medición, no una prueba |

Los bancos `ciego-1-v82.json` y `ciego-2-v82.json` de la ronda madrugada son **parciales**: se
repartieron por paridad de categoría sobre `judge-tasks.json`, pero las 840 respuestas ya existían.
Está declarado en el [ADR 0121 §7](../../adr/0121-blind-banks-v82.md).

**Los bancos `banco-ciego-{1,2}-v82.json` de esta fase son completos**, y el artefacto sellado lo
demuestra con un campo: `respuestas_generadas: false`.

## 2 · Los cinco pasos

### Paso 1 · Fuente neutral, escrita antes de mirar nada

Los temas salen de **dos listas escritas a mano en el script**, no de un muestreo de resultados
previos ni de las categorías que el proyecto ya sabe que gana o pierde:

- **banco 1**: oficios y vida práctica — fontanería, electricidad doméstica, cocina diaria, jardinería,
  costura, carpintería, mecánica básica de coche, primeros auxilios, ahorro doméstico, mudanzas.
- **banco 2**: ciencia y naturaleza — astronomía observacional, geología, meteorología, botánica,
  zoología, química cotidiana, óptica, acústica, ecología, oceanografía.

**Cero temas compartidos**, y el script **aborta** si hay intersección.

### Paso 2 · Reglas de generación fijas

Diez temas por banco × ocho plantillas = **80 tareas por banco**. Las plantillas son de forma, no de
contenido: «explica», «compara», «enumera», «resume»…

La dificultad se asigna **por posición de la plantilla** (`fácil·fácil·media·media·media·difícil·difícil·difícil`),
no evaluando la tarea. Evaluar la dificultad al construir sería una forma de mirar el resultado antes
de tiempo.

### Paso 3 · `requires_roles` se declara **vacío**

```json
"requires_roles": []
```

**Esto es deliberado y es el punto más fácil de estropear.** Si al construir se rellenara
`requires_roles` con lo que cada tarea «necesita», el banco estaría podado sabiendo qué se va a medir
después. El reparto por roles se decide **en la medición**, no al construir.

### Paso 4 · Sellar antes de que exista ninguna respuesta

El sello es el `sha256` del JSON canónico:

```python
canonico = json.dumps(tareas, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
sello = hashlib.sha256(canonico.encode("utf-8")).hexdigest()
```

Claves ordenadas y sin espacios, para que el sello no dependa del formateo. Y el artefacto se escribe
con:

| campo | valor en el momento de sellar |
| --- | --- |
| `fecha_del_sello` | `2026-11-08` |
| `sellado_antes_de_generar` | `true` |
| `respuestas_generadas` | **`false`** |

**`respuestas_generadas: false` es la prueba.** Si alguien regenera el banco después de medir, el
campo cambia o el sello deja de cuadrar, y `--check` lo detecta.

### Paso 5 · Ninguna tarea se toca después de sellar

Si hay que cambiar algo del banco, **se cambia el plan y se vuelve a sellar con fecha nueva**. Un
banco que se edita después de ver los primeros resultados ya no es el banco que se selló, y el sello
seguiría diciendo que sí lo es.

## 3 · La verificación

```bash
.venv/Scripts/python.exe scripts/build-blind-banks-phase2-v82.py --check
```

Reconstruye el `sha256` de las tareas, lo compara con el publicado y **falla** si no coincide. Además
comprueba que los dos bancos no compartan ni un `id` ni un tema.

## 4 · La potencia, que se calcula y no se supone (T22)

`n = 80` no es una cifra redonda elegida por comodidad. Sale del test binomial exacto de una cola con
`p0 = 0,02` (probabilidad de resolver por azar), `p1 = 0,20` (alternativa que interesa detectar) y
`α = 0,05`:

| n | potencia |
| ---: | ---: |
| 60 | 0,9990 |
| **80** | **0,9999** |
| 100 | 1,0000 |

**La potencia sobra, y eso hay que decirlo con la misma claridad que si faltara.** Con 60 tareas ya
se supera 0,99; se eligen 80 porque el banco se construye una vez y se usa en varias rondas, y porque
el criterio de descarte (`célula_sola_puede`) va a quitar tareas.

> **Una potencia de 0,9999 no es una virtud del banco: es que la alternativa es fácil de detectar.**
> Lo difícil no es distinguir 0,02 de 0,20; es que el efecto real esté cerca de 0,20. Si estuviera en
> 0,05, con 80 tareas la potencia caería por debajo de 0,80 y habría que decirlo.

## 5 · Lo que este protocolo no resuelve

- **No hace ciego al observador.** quien construye los bancos sabe qué contienen; lo que no sabe es qué
  contestará el sistema.
- **No garantiza que los temas sean representativos** del uso real. Son dos listas de diez temas
  escritas por una persona.
- **No convierte los bancos en independientes de los de la ronda anterior** en cuanto a *estilo* de
  pregunta: las ocho plantillas son las mismas para los 160 tareas.
