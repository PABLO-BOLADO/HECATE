# A/B de las cuatro formulaciones en los dos bancos ciegos

- **Fecha:** 2026-11-06
- **Ticket:** T49
- **Reglas:** R3, R48, R69 · [ADR 0094](../adr/0094-composition-formulations.md)
- **Reproducir:** los ocho comandos de §4, uno por celda de la tabla

## 1 · La tabla completa

| formulación | banco | reales | tejido | célula | `p` | score híbrido | control (máx) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **P1** concatenar | ciego 1 | 50 | **3** | 0 | **0,125** | **0,4658** | 3 |
| **P1** concatenar | ciego 2 | 59 | **1** | 0 | **0,500** | **0,3929** | 1 |
| **P2** por paso | ciego 1 | 66 | 0 | 0 | 1,000 | 0,3985 | 0 |
| **P2** por paso | ciego 2 | 73 | 1 | 0 | 0,500 | 0,3523 | 1 |
| **P3** primera frase | ciego 1 | 48 | **3** | 0 | **0,125** | **0,4670** | 3 |
| **P3** primera frase | ciego 2 | 59 | 1 | 0 | 0,500 | 0,3981 | 1 |
| **P4** paso + confianza | ciego 1 | 66 | 0 | 0 | 1,000 | 0,3985 | 0 |
| **P4** paso + confianza | ciego 2 | 73 | 0 | 0 | 1,000 | 0,3523 | 1 |

## 2 · Criterio de R69 y resultado

**`score(P2) > score(P1) + 0,03`.** Medido:

| banco | P1 | P2 | Δ | ¿cumple? |
| --- | ---: | ---: | ---: | --- |
| ciego 1 | 0,4658 | 0,3985 | **−0,0673** | **no** |
| ciego 2 | 0,3929 | 0,3523 | **−0,0406** | **no** |

**P2 no mejora P1 en ninguno de los dos bancos: lo empeora en los dos.**

## 3 · El orden de las cuatro, y por qué el orden importa más que la cifra

| banco | 1.º | 2.º | 3.º | 4.º |
| --- | --- | --- | --- | --- |
| ciego 1 | P3 (0,4670) | P1 (0,4658) | P2 = P4 (0,3985) | — |
| ciego 2 | P3 (0,3981) | P1 (0,3929) | P2 = P4 (0,3523) | — |

**El orden es idéntico en los dos bancos**, y eso sí es un resultado sólido: no es ruido. Pero la
distancia entre el primero y el segundo es **0,0012** y **0,0052** — dos y cinco milésimas—, así que
la ventaja de P3 sobre P1 **no es utilizable**.

Y la distancia entre el segundo y el tercero es **0,067** y **0,041**: componer **por paso** es
sistemáticamente peor que **concatenar**. Eso es una diferencia de orden de magnitud, no un empate.

## 4 · Los ocho comandos

```bash
for n in 1 2; do
  for f in p1 p2 p3 p4; do
    python scripts/measure-collective-intelligence.py \
      --formulacion "$f" \
      --volcado "examples/emergence-blind-$n-v79.json" \
      --banco-compuesto "examples/banco-ciego-$n-v79.json" \
      --sufijo "v79-ciego-$n-$f"
  done
done
```

## 5 · Conclusión del A/B

1. **Ninguna formulación supera el umbral de R69** en ningún banco.
2. **P2 y P4 son la misma medida** (P4 delega en P2): el A/B tiene **tres** formulaciones reales, no
   cuatro.
3. **El orden es estable** entre bancos, lo que descarta que la comparación sea ruido.
4. **Componer por paso es peor**, y la causa ya se había medido en la ronda 78 sobre las mismas 61
   tareas del banco ampliado (0,4061 contra 0,4590). **El resultado se repite en bancos ciegos.**
