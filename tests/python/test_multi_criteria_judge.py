"""Tests del juez multicriterio.

Lo que se fija:

- El ajuste por minimos cuadrados sin intercepto produce pesos que reconstruyen el objetivo.
- **El barrido del castigo por longitud sube el `R²` de forma monotona.** Es la demostracion de
  que el criterio de aceptacion del ticket 6 esta mal planteado, y se fija para que nadie lo
  «arregle» cambiando el juez en vez de la metrica.
- La metrica correcta: el juez castiga el relleno.
"""

from __future__ import annotations

import statistics

import pytest

from hecate.runtime.multi_criteria_judge import MultiCriteriaJudge, Pesos

pytestmark = pytest.mark.slow


def _pearson(x: list[float], y: list[float]) -> float:
    mx = statistics.fmean(x)
    my = statistics.fmean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    if sx == 0 or sy == 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True)) / (sx * sy)


def test_los_pesos_aprendidos_reconstruyen_el_objetivo() -> None:
    """Ajuste contra una combinacion conocida: el `R²` del ajuste debe ser 1."""
    embeddings = [0.1, 0.4, 0.7, 0.9, 0.3, 0.6]
    graduados = [0.2, 0.5, 0.6, 0.8, 0.4, 0.7]
    longitudes = [1.0, 40.0, 80.0, 120.0, 200.0, 240.0]
    objetivo = [
        0.3 * e + 0.5 * g + 0.2 * (1 - min(long, 240.0) / 240.0)
        for e, g, long in zip(embeddings, graduados, longitudes, strict=True)
    ]
    juez = MultiCriteriaJudge()
    ajuste = juez.ajustar(embeddings, graduados, longitudes, objetivo, "sintetico")
    assert ajuste.r2_del_ajuste > 0.9999
    assert ajuste.muestras == 6


def test_una_respuesta_vacia_no_puntua() -> None:
    """Sin senales no hay nota: el juez no tiene intercepto."""
    juez = MultiCriteriaJudge(Pesos(1.0, 1.0, 1.0))
    assert juez.puntuar([0.0], [0.0], [0.0]) == [0.0]


def test_subir_el_castigo_por_longitud_sube_el_r2() -> None:
    """La demostracion del ticket 6, fijada como test.

    `R²` es el cuadrado de una correlacion, y **crece en valor absoluto** cuando se añade a la
    nota una funcion lineal de la longitud. Por tanto el juez que mas castiga la verbosidad es el
    que mas `R²` saca. Pedir `R² < 0,20` y pedir un castigo explicito a la longitud son criterios
    incompatibles, y aqui queda escrito.
    """
    longitudes = [float(n) for n in range(0, 241, 10)]
    embeddings = [0.5] * len(longitudes)  # constante: no aporta correlacion con la longitud
    graduados = [0.5] * len(longitudes)

    anteriores = -1.0
    for peso in (0.0, 0.5, 1.0, 2.0, 4.0):
        juez = MultiCriteriaJudge(Pesos(1.0, 1.0, peso))
        notas = juez.puntuar(embeddings, graduados, longitudes)
        r2 = _pearson(longitudes, notas) ** 2
        # Tolerancia de coma flotante: el barrido satura en 1,0 y `1.0 > 1.0000000000000004`
        # falla por ruido de redondeo, no por el fenomeno.
        assert r2 >= anteriores - 1e-9, f"con peso {peso} el R² bajo a {r2:.4f}"
        anteriores = max(anteriores, r2)
    assert anteriores > 0.8, "el barrido deberia terminar con un R² muy alto"


def test_con_pesos_iguales_castiga_el_relleno() -> None:
    """La metrica que si mide lo que se quiere: lo relleno puntua menos que lo limpio."""
    juez = MultiCriteriaJudge(Pesos(1.0, 1.0, 1.0))
    limpia = juez.puntuar([1.0], [1.0], [5.0])[0]
    rellena = juez.puntuar([1.0], [1.0], [240.0])[0]
    assert rellena < limpia


def test_los_pesos_se_normalizan() -> None:
    """Escalar los tres pesos no cambia la nota, solo la escala."""
    uno = MultiCriteriaJudge(Pesos(1.0, 1.0, 1.0))
    otro = MultiCriteriaJudge(Pesos(10.0, 10.0, 10.0))
    assert uno.puntuar([0.6], [0.4], [100.0]) == pytest.approx(otro.puntuar([0.6], [0.4], [100.0]))
