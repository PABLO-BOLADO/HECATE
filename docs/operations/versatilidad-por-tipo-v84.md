# Versatilidad por tipo · ronda 84

- **Ticket**: T49–T50 del prompt 84
- **Reglas**: R78, R81, R102
- **ADR**: [`0134-versatility-by-type.md`](../adr/0134-versatility-by-type.md) (R102)
- **Artefacto**: `examples/pool-v81.json`, `examples/ejes-ciegos-v82.json`

## 1 · Las siete brechas, con su forma

| categoría | tejido | mejor célula | brecha | ¿gana? |
| --- | ---: | ---: | ---: | --- |
| `matematicas` | 0,7903 | 0,8452 | **−0,0549** | no |
| `codigo` | 0,7235 | 0,8044 | **−0,0809** | no |
| `creatividad` | 0,3382 | 0,4126 | **−0,0744** | no |
| `uso_herramientas` | 0,6538 | 0,7004 | **−0,0466** | no |
| `conocimiento` | 0,6225 | 0,6858 | **−0,0633** | no |
| `razonamiento` | 0,6187 | 0,6721 | **−0,0534** | no |
| `depuracion` | 0,5622 | 0,6785 | **−0,1163** | no |

| estadístico de la brecha | valor |
| --- | ---: |
| mínimo | −0,0466 |
| máximo | −0,1163 |
| rango | **0,0697** |
| media | −0,0698 |
| desviación típica | **0,0214** |

## 2 · La forma de la brecha decide la atribución

**Las siete brechas son pequeñas, negativas y uniformes.** El rango es de 7 puntos porcentuales y la
desviación típica de 2,1.

**Dos firmas posibles y son distintas:**

| forma de la brecha | qué significa | plan |
| --- | --- | --- |
| **grande y desigual** | faltan especialistas: gana donde hay nicho y pierde donde no | ampliar el pool |
| **pequeña y uniforme** ← **la medida** | la agregación resta lo mismo en todas partes | arreglar la agregación |

**La firma medida es la segunda**, y coincide con lo que la ronda 83 encontró por otra vía: el tejido
consulta tres células, usa una y paga tres. Ese impuesto se cobra igual en las siete categorías.

## 3 · Lo que R102 añade a la publicación

1. **Nunca una sola cifra de versatilidad.** Siete brechas o no hay medición.
2. **Se publica la dispersión** (rango y desviación), porque es lo que atribuye el cuello.
3. **Una categoría con cero composiciones se marca `no llega`**, no `no mejora`:
   `creatividad` tiene **0 de 20** tareas alcanzadas.
4. **El cuello se atribuye con la forma de la brecha**, no con la categoría donde duele más.

## 4 · Lo que este eje no permite afirmar

- **No permite decir que la versatilidad es 0,0000 y nada más.** Ese cero esconde siete brechas
  pequeñas y uniformes, que es información distinta de siete brechas grandes.
- **No permite culpar al pool.** Ya se corrigió una vez (ADR 0126): el cuello es la agregación.
- **No permite añadir un modelo.** El candidato medido, `qwen2.5-coder-1.5b`, incumple R71 en los tres
  criterios: Δ **−0,0852**, `p = 0,777`, **3,05×** tokens.

## 5 · Estado del eje

**`no manifiesta`**, con **0 categorías ganadas de las 2 exigidas**. El cuello se nombra como
**agregación**, y su palanca es la misma que la del eje de cobertura: **síntesis de fragmentos**
(ADR 0131), declarada como `propuesta_con_ADR`.

**Un eje que no manifiesta no se abandona: se nombra su cuello y se escribe un plan.**
