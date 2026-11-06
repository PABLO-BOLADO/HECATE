"""Potencia real del test de signos sobre pares discordantes (R73).

# Por que la formula del enunciado no sirve

El enunciado propone `poder ~ 1 - (1-p0)^N`, que es la probabilidad de ver **al menos un** acierto.
Eso no es potencia: no dice nada sobre cruzar el umbral de decision.

La prueba que el proyecto usa es de **signos sobre pares discordantes**. Si la celula sola nunca
gana, entonces con `d` pares discordantes todos del lado del tejido, `p = 2^-d`, y el umbral
`p < 0,05` exige **`d >= 5`**.

Por tanto la potencia es: `P(al menos 5 aciertos | N tareas, tasa real r)` con
`Binom(N, r)`, donde `r` es la proporcion de tareas en que el tejido acierta y la mejor celula no.

**Y aqui esta la trampa:** la `r` que se usa para disenar el banco no puede ser la del banco que ya
funciono, porque esa es justo la que se quiere poner a prueba. Se tabula para varias `r`.
"""

from math import comb


def p_al_menos(k: int, n: int, r: float) -> float:
    """P(X >= k) con X ~ Binom(n, r), exacta."""
    return min(1.0, sum(comb(n, i) * r**i * (1 - r) ** (n - i) for i in range(k, n + 1)))


def n_para_potencia(r: float, potencia: float = 0.80, k: int = 5) -> int:
    """N minimo tal que P(X >= k) >= potencia."""
    for n in range(k, 5000):
        if p_al_menos(k, n, r) >= potencia:
            return n
    return -1


print("=== potencia a p<0,05 (hace falta d >= 5 pares discordantes) ===")
cabecera = f"{'r (tasa real)':>14}"
for n in (40, 61, 80, 100, 150):
    cabecera += f" {f'N={n}':>7}"
print(cabecera + f" {'N para 0,80':>12}")
for r in (0.02, 0.05, 0.08, 0.1148, 0.15):
    fila = [p_al_menos(5, n, r) for n in (40, 61, 80, 100, 150)]
    necesario = n_para_potencia(r)
    print(f"{r:14.4f} " + " ".join(f"{v:7.3f}" for v in fila) + f" {necesario:12d}")

print()
print("=== las tasas medidas ===")
print(f"  banco ampliado P1:  7/61  = {7 / 61:.4f}")
print(f"  banco ampliado P2: 11/76  = {11 / 76:.4f}")
print(f"  validacion P1:      1/49  = {1 / 49:.4f}")
print(f"  validacion P2:      0/68  = {0 / 68:.4f}")
print()
print("=== si la tasa real fuera la del banco ampliado (0,1148) ===")
print(f"  P(observar <=1 acierto en 49 tareas) = {1 - p_al_menos(2, 49, 0.1148):.5f}")
print("  <- esto es lo que mide si el fallo de validacion es azar o es una tasa distinta")
