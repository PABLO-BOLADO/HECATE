# ADR 0079 · El banco compuesto (R57)

- **Estado:** aceptado
- **Fecha:** 2026-11-06
- **Cumple:** R57 del prompt 76.
- **Problema que resuelve:** el banco de 140 tareas es **ciego a la composición**, y por eso la
  emergencia no se ha podido medir en siete rondas.

## 1 · Por qué el banco de 140 no sirve para esto

Las 140 tareas del `quality-bank` son de **una** categoría cada una. Eso significa que:

- una célula que sepa matemáticas **puede** resolver una tarea de matemáticas sola;
- una célula que no las sepa **no puede**, y ninguna otra célula la ayuda porque el router manda la
  tarea a una sola;
- **ninguna tarea exige dos capacidades a la vez**, así que **no existe la oportunidad de componer**.

Medir «emergencia» ahí no es que dé un resultado pequeño: es que **el experimento no tiene tratamiento**.
Es como medir si un equipo gana partidos de tenis individual.

## 2 · La tarea compuesta, con sus campos

```json
{
  "id": "C-001",
  "requires": ["matematicas", "codigo"],
  "requires_roles": ["Specialist(matematicas)", "Specialist(codigo)"],
  "pasos": [
    {"dimension": "matematicas", "enunciado": "..."},
    {"dimension": "codigo", "enunciado": "..."}
  ],
  "solucion_esperada": "...",
  "celula_sola_puede": false,
  "medido_con": "EmbeddingJudge · all-MiniLM-L6-v2"
}
```

| campo | tipo | para qué |
| --- | --- | --- |
| `id` | string | identificador estable |
| `requires` | lista de dimensiones | qué capacidades exige; **≥2** por definición |
| `requires_roles` | lista de roles | qué rol de célula hace falta por paso |
| `pasos` | lista | cada paso declara **su** dimensión: es lo que impide que una célula sola la resuelva |
| `solucion_esperada` | string | contra esto se puntúa con `EmbeddingJudge` |
| `celula_sola_puede` | bool | **medido**, no supuesto |
| `medido_con` | string | el instrumento, para que la cifra sea reproducible |

## 3 · `célula_sola_puede` se mide, no se declara

Es el campo que hace que el banco valga o no valga. **Se mide empíricamente**: para cada tarea, cada
una de las seis células la resuelve sola, y si alguna saca `score ≥ 0,60` **la tarea no es compuesta**.

Una tarea que una célula resuelve sola no mide composición: mide que esa célula es buena. **Se descarta
o se sube de dificultad**, y el descarte se publica con su cifra porque un banco del que se tiran
tareas sin decirlo es un banco elegido a mano.

## 4 · Criterios de composición

Una tarea entra en el banco si y solo si:

1. **`len(requires) ≥ 2`** — exige al menos dos capacidades distintas.
2. **Ninguna célula la resuelve sola** con `score ≥ 0,60` — medido, no supuesto.
3. **Cada paso es puntuable automáticamente** contra `solucion_esperada` con `EmbeddingJudge`.
4. **El paso 2 depende del paso 1** — no son dos tareas pegadas; la respuesta del segundo usa el
   resultado del primero. Sin esto, la composición sería paralela y un solo prompt podría pedir ambas.

## 5 · El criterio de éxito

> **razón = tareas resueltas por el tejido / tareas resueltas por la mejor célula > 1, con p < 0,05
> por test binomial sobre ≥20 tareas.**

**Por qué binomial y no una media:** la unidad es la tarea y el resultado es binario (resuelta o no).
Comparar medias de `score` ocultaría el caso que importa —el tejido resuelve tareas que la célula no—
detrás de una mejora de décimas.

**Por qué ≥20 tareas:** con `p = 0,5` y 20 ensayos, hacen falta **15 éxitos** para bajar de 0,05 en una
cola. Con menos de 20, ninguna razón es defendible.

## 6 · Lo que este ADR **no** permite

- **No permite ampliar el banco hasta que dé el resultado buscado.** El tamaño se fija en T26 y T27
  (35 tareas) y lo que sobreviva al filtro de §3 es el banco. Si quedan 12, se publica con 12 y no se
  toca el criterio de `p`.
- **No permite cambiar el umbral de 0,60 a mitad.** Está en el [ADR 0076](0076-release-v75.md) y en la
  regla de resolución desde el prompt 73.
- **No permite publicar la razón sin el control negativo.** El barajado de `requires` (T37) es
  obligatorio: si el tejido gana **también** con las etiquetas barajadas, el instrumento miente y el
  resultado no vale.
