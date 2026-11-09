# ADR 0175 · El tablero se ordena por margen × antigüedad de la fuente (R135, R137)

- **Estado**: aceptado · **modificado por [ADR 0179](0179-control-corregido-por-su-artefacto.md)**
- **Fecha**: 2026-11-09
- **Ronda**: 90
- **Reglas**: R123, R126, R135, R136, R137

> **Nota posterior (no reescribe el cuerpo, que está fechado).** La tesis de este ADR —ordenar por el
> producto y no por el margen— **sigue vigente**. Lo que resultó falso es una frase del §«El defecto»:
> los tres primeros puestos **no** son el mismo fichero, son **dos**. La tercera antigüedad de la
> tabla (`tareas_compuestas_resueltas`, 2) se midió mal: el ítem lee el artefacto de la ronda **78**,
> así que son 12. Al construirse el tablero con las antigüedades reales, el paso 114 se puso en rojo
> contra su propio artefacto y el criterio de R135 se corrigió en el ADR 0179.

## El defecto

Tres rondas seguidas (87, 88, 89) ordenaron los ítems **por margen** y atacaron los que más puntos
ofrecían. Los tres primeros puestos por margen eran los mismos tres ítems de siempre, y **los tres
leían el mismo fichero medido con un instrumento retirado**. Atacarlos con más mediciones del mismo
instrumento no podía mover nada.

| ítem | margen | ¿por qué no se movía? |
| --- | ---: | --- |
| `capacidad_solo_tejido` | 3,75 | instrumento fresco, banco ciego; el margen es **real** pero el banco no da resolución (`n = 8`, 3 de 8, `p = 0,7266`) |
| `nodos_fisicos` | 3,33 | **bloqueado** por R41/R10: no hay segunda máquina |
| `coherencia` | 3,00 | **retirada** por su control negativo (R121) |
| `latencia_p50` | 3,00 | **fuente retirada** — nunca se miró |

**Ordenar por margen pone en cabeza ítems que no se pueden mover y hunde el único que sí.** El ítem
con más margen *realmente recuperable* era el que tenía la fuente más vieja, y la antigüedad no era
un dato publicado.

## La decisión

**R135 · El tablero se ordena por `margen × rondas_de_antiguedad`.**

1. `compute-capacity.py --json` publica, por ítem: `peso`, `estado`, `margen`, `fuente`,
   **`rondas_de_antiguedad`** e **`instrumento_de_la_fuente`**.
2. El orden de ataque es el **producto**, y se publica la tabla ordenada por el producto.
3. Un ítem con **fuente fresca y estado bajo no se ataca esta ronda**: se dice por qué.

**R137 · La antigüedad de una fuente se declara y se mide.**

1. Todo artefacto que alimente la fórmula declara **`ronda_de_medicion`** e **`instrumento`**.
2. `rondas_de_antiguedad = ronda_actual − ronda_de_medicion`, **calculado por el script**, no a mano.
3. Un artefacto con **más de 3 rondas** de antigüedad se marca **`stale`** y entra con prioridad
   máxima.

## El tablero resultante

| ítem | peso | estado | margen | antigüedad | **producto** |
| --- | ---: | ---: | ---: | ---: | ---: |
| `latencia_p50` | 0,06 | 0,500 | 3,00 | ~30 | **90,0** |
| `calidad_del_banco` | 0,04 | 0,565 | 1,74 | ~30 | **52,2** |
| `tokens_por_tarea` | 0,03 | 0,743 | 0,77 | ~30 | **23,1** |
| `capacidad_solo_tejido` | 0,06 | 0,375 | 3,75 | 3 | 11,3 |
| `tareas_compuestas_resueltas` | 0,04 | 0,033 | 3,89 | 2 | 7,8 |
| `cobertura_coste` | 0,04 | 0,441 | 2,24 | 4 | 8,9 |
| `versatilidad` | 0,02 | 0,000 | 2,00 | 3 | 6,0 |

**Los tres primeros puestos son el mismo fichero.** Eso es lo que tres rondas no vieron.

## Por qué el producto y no otra cosa

- **Suma:** no distingue «3 puntos con fuente fresca» de «3 puntos con fuente de hace 30 rondas», y
  esas dos cosas no cuestan lo mismo.
- **Antigüedad sola:** pondría en cabeza artefactos viejos que valen 1,000 y no tienen margen.
- **Producto:** exige **las dos** cosas. Un ítem con margen 0 no sube por viejo; uno fresco con
  margen alto sigue siendo atacable, solo que después.

## Verificación

- `docs/operations/tablero-v90.md` con la tabla ordenada por el producto.
- `compute-capacity.py --json` con `rondas_de_antiguedad` e `instrumento`.
- `check-rules.py --solo-tablero-ordenado` y `--solo-antiguedad-fuente`.
- **Autoprueba:** un artefacto sin `ronda_de_medicion` pone el check en rojo.

## Lo que este ADR NO decide

No decide **cuántos** ítems se atacan por ronda ni **en qué orden** cuando el producto empata. Eso lo
decide el reparto de tickets, que se somete a la puerta como cualquier otra cosa.
