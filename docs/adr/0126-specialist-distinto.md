# ADR 0126 · Un `Specialist` es un par (modelo, nicho) distinto, y el pool de v4.3.1 ya cumple

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R71, R85, R94
- **Mide sobre**: `examples/pool-v81.json`
- **Ticket**: T3 de la ronda 83

## 1 · La afirmación que se comprueba, y que no se sostiene

El diagnóstico del prompt 83 afirma: «**los dos `Specialist` son la misma célula (`qwen2.5-3b`)**;
no hay especialización real».

**`examples/pool-v81.json` dice otra cosa:**

| `Specialist` | célula | nicho | nota | nichos que cubre |
| --- | --- | --- | ---: | --- |
| 1 | **`llama-3.2-3b`** | `matematicas` | 0,7270 | `codigo`, `matematicas` |
| 2 | **`qwen2.5-3b`** | `conocimiento` | 0,6404 | `conocimiento` |

**Modelos distintos. Nichos distintos.** El par (modelo, nicho) es único en los dos casos, que es
exactamente lo que R94 exige. **La regla se cumple desde la ronda 81.**

## 2 · La regla, con la forma que se adopta

Un `Specialist` cuenta si y sólo si:

1. **El modelo es distinto** del de todo otro `Specialist` del pool.
2. **El nicho es distinto** del de todo otro `Specialist` del pool.
3. **La nota del nicho está medida** con el juez de tres componentes sobre un banco con sello (R71).

Un `Specialist` que repita modelo **no cuenta**: se declara en el pool con el motivo.

## 3 · Por qué la versatilidad sale 0/2 aunque el pool cumpla

Con `categorias_ganadas = []` en los dos bancos, el eje de versatilidad marca **0,0000** y su cuello
se atribuyó al **pool**. La medición por categoría dice otra cosa:

| categoría | tejido | mejor célula | brecha |
| --- | ---: | ---: | ---: |
| matematicas | 0,7903 | 0,8452 | −0,0549 |
| codigo | 0,7235 | 0,8044 | −0,0809 |
| creatividad | 0,3382 | 0,4126 | −0,0744 |
| uso_herramientas | 0,6538 | 0,7004 | −0,0466 |
| conocimiento | 0,6225 | 0,6858 | −0,0633 |
| razonamiento | 0,6187 | 0,6721 | −0,0534 |
| depuracion | 0,5622 | 0,6785 | −0,1163 |

**El tejido pierde en las siete, por entre 0,047 y 0,116.** La brecha es **sistemática y pequeña**: no
es el perfil de un pool sin especialistas —eso daría brechas grandes y desiguales—, es el perfil de
**una agregación que resta valor de forma uniforme**. Coincide con el hallazgo de T9: consulta tres
células, usa una, paga tres.

> **El cuello de la versatilidad no está en el pool. Está en el mismo sitio que el de la cobertura:
> la falta de composición.** Cambiar el pool no movería las siete brechas; cambiar la agregación sí.

## 4 · Qué se hace con esto

- **No se añade un tercer modelo.** El candidato medido, `qwen2.5-coder-1.5b`, **no entra por R71**:
  Δ −0,0852 (mínimo +0,02), `p = 0,777` y 3,05× tokens. Añadirlo sería empeorar el pool para poder
  decir que se movió una cifra.
- **Se corrige la atribución del cuello** en el eje de versatilidad: `pool` → `agregación`.
- **R94 queda como guardián**, no como tarea pendiente: la comprobación `--solo-specialist-distinto`
  falla si en el futuro alguien declara dos `Specialist` con el mismo modelo.
