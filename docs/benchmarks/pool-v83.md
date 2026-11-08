# El pool, medido · ronda 83

- **Ticket**: T21 del prompt 83
- **Reglas**: R71, R85, R94
- **ADR**: [`0126-specialist-distinto.md`](../adr/0126-specialist-distinto.md)
- **Artefacto**: `examples/pool-v81.json`

## 1 · La afirmación que se comprueba

El prompt 83 declara: «**2 `Specialist`, ambos `qwen2.5-3b`. Los dos `Specialist` son la misma célula
con dos nichos asignados. Eso no es un pool especializado.**»

**`pool-v81.json` no dice eso.**

| `Specialist` | célula | modelo | nicho | nota del nicho | nichos cubiertos |
| --- | --- | --- | --- | ---: | --- |
| 1 | `llama-3.2-3b` | Llama 3.2 3B | `matematicas` | **0,7270** | `codigo`, `matematicas` |
| 2 | `qwen2.5-3b` | Qwen 2.5 3B | `conocimiento` | **0,6404** | `conocimiento` |

**Modelos distintos. Nichos distintos. Notas medidas con el juez de tres componentes.** El par
(modelo, nicho) es único en los dos casos, que es exactamente lo que R94 exige: **se cumple desde la
ronda 81.**

## 2 · El pool completo, por nota

| célula | nota en el banco |
| --- | ---: |
| `llama-3.2-3b` | **0,7270** |
| `qwen2.5-coder-1.5b` | 0,6419 |
| `qwen2.5-3b` | 0,6404 |
| `qwen2.5-0.5b` | 0,6159 |
| `qwen2.5-coder-0.5b` | 0,5505 |
| `smollm2-360m` | 0,5160 |
| `smollm2-135m` | 0,3523 |

**Seis células en producción más el candidato.** El pool es variable por naturaleza, como R0 exige.

## 3 · El candidato que se midió y no entró

`qwen2.5-coder-1.5b`, 1 117 320 768 B, q4_k_m:

| criterio R71 | umbral | medido | ¿cumple? |
| --- | ---: | ---: | --- |
| delta de nota | ≥ +0,02 | **−0,0852** | no |
| `p` | < 0,05 | **0,7773** | no |
| ratio de tokens | ≤ 1,15 | **3,0491** | no |

**No entra.** Añadirlo para poder escribir «3 Specialist» sería empeorar el pool para mover una cifra.

## 4 · Por qué la versatilidad sale 0/2 si el pool cumple

| categoría | tejido | mejor célula | brecha |
| --- | ---: | ---: | ---: |
| matematicas | 0,7903 | 0,8452 | −0,0549 |
| codigo | 0,7235 | 0,8044 | −0,0809 |
| creatividad | 0,3382 | 0,4126 | −0,0744 |
| uso_herramientas | 0,6538 | 0,7004 | −0,0466 |
| conocimiento | 0,6225 | 0,6858 | −0,0633 |
| razonamiento | 0,6187 | 0,6721 | −0,0534 |
| depuracion | 0,5622 | 0,6785 | −0,1163 |

**El tejido pierde en las siete.** Y pierde **por poco y de forma parecida** en todas: entre 0,047 y
0,116.

**La firma de un pool sin especialistas es una brecha grande y desigual** —ganaría donde el especialista
está y perdería donde no—. **La firma que se mide es pequeña y uniforme**, que es lo que produce una
agregación que resta valor de la misma manera en todas las categorías.

> **El cuello de la versatilidad no es el pool. Es la misma agregación que hunde la cobertura.**

## 5 · Corrección que se aplica

**Se corrige la atribución del cuello** en `manifestacion-v82.md`: `versatilidad → pool` pasa a
`versatilidad → agregación`, con la tabla de brechas como evidencia.

**No se añade ningún modelo.** R94 queda como **guardián**, no como tarea: `--solo-specialist-distinto`
fallará si en el futuro alguien declara dos `Specialist` con el mismo modelo.
