# ADR 0134 · R102 · La versatilidad se mide por tipo, y con este pool da cero en las siete

- **Estado**: aceptado, **vinculante**
- **Fecha**: 2026-11-08
- **Reglas**: R78, R81, R102
- **Refuerza**: [`0126-specialist-distinto.md`](0126-specialist-distinto.md)
- **Ticket**: T5 de la ronda 84

## 1 · Qué se mide, y por qué no se podía medir antes

El eje de versatilidad se publicó como **0,0000 (0 de 2)** en los dos bancos, con `categorias_ganadas = []`.
La cifra era correcta y **no decía nada**: no distinguía «el tejido pierde por poco en las siete» de
«el tejido pierde por mucho en tres y gana en cuatro».

**R102 obliga a desagregar por categoría**, con la brecha de cada una.

## 2 · Las siete categorías, con su brecha

| categoría | tejido | mejor célula | brecha | ¿gana? |
| --- | ---: | ---: | ---: | --- |
| `matematicas` | 0,7903 | 0,8452 | **−0,0549** | no |
| `codigo` | 0,7235 | 0,8044 | **−0,0809** | no |
| `creatividad` | 0,3382 | 0,4126 | **−0,0744** | no |
| `uso_herramientas` | 0,6538 | 0,7004 | **−0,0466** | no |
| `conocimiento` | 0,6225 | 0,6858 | **−0,0633** | no |
| `razonamiento` | 0,6187 | 0,6721 | **−0,0534** | no |
| `depuracion` | 0,5622 | 0,6785 | **−0,1163** | no |

**Siete de siete, con brechas entre 0,047 y 0,116.** Pequeñas y **uniformes**.

**La uniformidad es el dato.** La firma de un pool sin diversidad es una brecha **grande y desigual**:
ganaría donde hay especialista y perdería donde no. La que se mide es pequeña y en las siete, que es la
firma de **una agregación que resta valor de la misma manera en todas partes**.

## 3 · La regla

**R102 · La versatilidad se publica por categoría, con la brecha de cada una y su desviación.**

1. **Nunca una sola cifra de versatilidad.** Se publican las siete brechas.
2. **Se publica la dispersión de las brechas** (rango y desviación). Una brecha uniforme y una brecha
   desigual tienen causas distintas y planes distintos.
3. **Una categoría con cero composiciones se marca `no llega`**, no `no mejora`. En esta ronda:
   `creatividad`, con **0 de 20** tareas alcanzadas.
4. **El cuello se atribuye con la forma de la brecha, no con la categoría donde duele más.**

## 4 · Lo que este ADR no permite

- **No permite atribuir el cuello al pool** cuando las brechas son uniformes. Ya se corrigió una vez:
  el ADR 0126 fijó que el cuello es la **agregación**.
- **No permite añadir un modelo** para «arreglar» la versatilidad con el candidato medido:
  `qwen2.5-coder-1.5b` incumple R71 en los tres criterios (Δ −0,0852, `p = 0,777`, 3,05× tokens).
- **No permite declarar el eje medido** mientras no haya una sola categoría donde el tejido gane.
  **Hoy hay cero.**
