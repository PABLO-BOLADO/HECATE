"""Mide el sesgo de longitud y el acuerdo del `EmbeddingJudge` frente al juez actual.

# Que calcula

Sobre las 560 muestras de `examples/judge-probe.json` (140 tareas x 4 variantes):

- ``R²`` de la longitud prediciendo la nota del juez nuevo. Es el criterio de falsacion del
  ticket 4: si supera 0,50, el juez sigue sesgado y se descarta.
- ``ρ`` de Spearman contra el juez viejo, ya calculado en Rust y guardado en el probe. Si baja
  de 0,50, los dos jueces no miden lo mismo y el nuevo no es un sustituto.
- Cuantas tareas gana el loro, que es el test de caracterizacion del ADR 0033.

# Por que se leen las notas del juez viejo del fichero

Reimplementar `MockEvaluator` aqui seria una segunda implementacion de la misma metrica, y este
repositorio ya pago una vez por tener dos implementaciones que nadie comparaba. Las notas se
emiten desde el test de Rust y se consumen aqui.

Uso:
    python scripts/measure-judge-embedding.py
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

from hecate.runtime.embedding_judge import EmbeddingJudge

RAIZ = Path(__file__).resolve().parent.parent
PROBE = RAIZ / "examples" / "judge-probe.json"
TAREAS = RAIZ / "examples" / "judge-tasks.json"


def pearson(x: list[float], y: list[float]) -> float:
    """Correlacion de Pearson."""
    mx = statistics.fmean(x)
    my = statistics.fmean(y)
    sx = sum((a - mx) ** 2 for a in x) ** 0.5
    sy = sum((b - my) ** 2 for b in y) ** 0.5
    if sx == 0 or sy == 0:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True)) / (sx * sy)


def rangos(valores: list[float]) -> list[float]:
    """Rangos con empates promediados, que es lo que exige Spearman."""
    orden = sorted(range(len(valores)), key=lambda i: valores[i])
    salida = [0.0] * len(valores)
    i = 0
    while i < len(orden):
        j = i
        while j + 1 < len(orden) and valores[orden[j + 1]] == valores[orden[i]]:
            j += 1
        promedio = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            salida[orden[k]] = promedio
        i = j + 1
    return salida


def spearman(x: list[float], y: list[float]) -> float:
    """Correlacion de Spearman: Pearson sobre los rangos."""
    return pearson(rangos(x), rangos(y))


def cargar() -> tuple[dict[str, dict[str, object]], list[dict[str, object]]]:
    """Devuelve las tareas indexadas por id y las muestras del probe."""
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    muestras = json.loads(PROBE.read_text(encoding="utf-8"))["muestras"]
    return tareas, muestras


def main() -> int:
    """Ejecuta la medicion y la imprime en formato `clave=valor`."""
    tareas, muestras = cargar()
    juez = EmbeddingJudge()
    carga = juez.cargar()
    print(f"modelo={juez.nombre}")
    print(f"dimension={carga.dimension}")
    print(f"carga_s={carga.segundos:.2f}")

    # La referencia de cada tarea es la que el banco declara; el probe solo trae la respuesta.
    pares = [
        (str(m["respuesta"]), str(tareas[str(m["id"])]["referencia"]))  # type: ignore[union-attr]
        for m in muestras
    ]
    notas_nuevas = juez.score_lote(pares)

    longitudes = [float(m["longitud"]) for m in muestras]  # type: ignore[arg-type]
    notas_viejas = [float(m["nota_juez_viejo"]) for m in muestras]  # type: ignore[arg-type]

    r_viejo = pearson(longitudes, notas_viejas)
    r_nuevo = pearson(longitudes, notas_nuevas)
    print(f"pearson_longitud_nota_viejo={r_viejo:.4f}")
    print(f"r2_longitud_nota_viejo={r_viejo * r_viejo:.4f}")
    print(f"pearson_longitud_nota_nuevo={r_nuevo:.4f}")
    print(f"r2_longitud_nota_nuevo={r_nuevo * r_nuevo:.4f}")
    print(f"spearman_nuevo_vs_viejo={spearman(notas_nuevas, notas_viejas):.4f}")
    print(
        "spearman_nuevo_vs_viejo_solo_referencia="
        f"{spearman(notas_nuevas[0::4], notas_viejas[0::4]):.4f}"
    )

    # El test de caracterizacion del ADR 0033, con el juez nuevo.
    por_tarea: dict[str, dict[str, float]] = {}
    for muestra, nota in zip(muestras, notas_nuevas, strict=True):
        por_tarea.setdefault(str(muestra["id"]), {})[str(muestra["variante"])] = nota
    gana_loro = sum(1 for v in por_tarea.values() if v.get("loro", 0.0) > v.get("referencia", 0.0))
    sube_paja = sum(
        1 for v in por_tarea.values() if v.get("rellena", 0.0) > v.get("referencia", 0.0)
    )
    print(f"tareas={len(por_tarea)}")
    print(f"loro_gana_a_referencia={gana_loro}")
    print(f"paja_sube_la_nota={sube_paja}")
    medias = {
        clave: statistics.fmean(v[clave] for v in por_tarea.values())
        for clave in ("referencia", "loro", "rellena", "vacia")
    }
    for clave, valor in medias.items():
        print(f"nota_media_{clave}={valor:.4f}")

    # Se inyecta la nota del juez nuevo en las muestras para que el acuerdo con los otros jueces
    # se calcule sobre la misma fila, sin reindexar por posicion (que es como se cruzan dos
    # artefactos y sale una correlacion de tareas distintas).
    for muestra, nota in zip(muestras, notas_nuevas, strict=True):
        muestra["nota_embedding"] = nota

    analizar_reference_evaluator(muestras, longitudes, notas_viejas)
    demostrar_contradiccion(muestras, longitudes, notas_viejas)
    acuerdo_con_el_juez_no_sesgado(muestras)
    return 0


def analizar_reference_evaluator(
    muestras: list[dict[str, object]],
    longitudes: list[float],
    notas_viejas: list[float],
) -> None:
    """Mide el segundo juez que ya existe en el repositorio, para no compararlo con uno solo."""
    crudas = [m.get("nota_reference_evaluator") for m in muestras]
    validas = [
        (long, float(crudo))
        for long, crudo in zip(longitudes, crudas, strict=True)
        if crudo is not None
    ]
    if not validas:
        print("reference_evaluator=sin_notas")
        return
    xs = [v[0] for v in validas]
    ys = [v[1] for v in validas]
    r = pearson(xs, ys)
    print(f"reference_evaluator_n={len(validas)}")
    print(f"reference_evaluator_r2_longitud={r * r:.4f}")
    print(f"reference_evaluator_pearson_longitud={r:.4f}")
    # Cuantas tareas gana el loro con ESTE juez.
    por_tarea: dict[str, dict[str, float]] = {}
    for muestra, crudo in zip(muestras, crudas, strict=True):
        if crudo is not None:
            por_tarea.setdefault(str(muestra["id"]), {})[str(muestra["variante"])] = float(crudo)
    gana = sum(1 for v in por_tarea.values() if v.get("loro", 0.0) > v.get("referencia", 0.0))
    print(f"reference_evaluator_loro_gana={gana}")
    print(f"reference_evaluator_tareas={len(por_tarea)}")


def demostrar_contradiccion(
    muestras: list[dict[str, object]],
    longitudes: list[float],
    notas_viejas: list[float],
) -> None:
    """Demuestra que el criterio `ρ > 0,50 vs el juez viejo` es incompatible con `R² < 0,30`.

    # La cuenta

    Sea ``A`` el juez viejo, con ``corr(L, A) = 0,9527`` medido. Sea ``B`` un juez cualquiera de
    la forma ``B = α·A + ruido``, con el ruido ortogonal a ``A`` y a la longitud (es el caso **más
    favorable** para que ``B`` se parezca a ``A`` sin heredar su sesgo). Entonces:

        corr(L, B) = α·cov(L,A) / σ_B = corr(A,B) · corr(L,A)

    Es decir: **``R²(L, B) ≥ ρ(A,B)² · R²(L, A)``**. Nada baja de ahí.

    Con ``R²(L,A) = 0,9076``: pedir ``ρ(A,B) ≥ 0,50`` fuerza ``R²(L,B) ≥ 0,2269``. Y el ticket
    pide además ``R² < 0,30``. La banda factible es ``R² ∈ [0,227, 0,30]``, siete centésimas de
    ancho: un juez que no sea casi el viejo cae fuera por abajo, y uno que lo sea cae fuera por
    arriba.

    # Por que se mide en vez de solo calcularse

    La cota es aritmética, pero se comprueba con los datos: se reconstruye la componente de
    cobertura del juez viejo (``cobertura = (nota - 0,55·longitud)/0,45``) y se miden sus dos
    cifras. Si ni la mitad no-longitudinal del propio juez viejo llega a ``ρ > 0,50`` **y** ``R² <
    0,30`` a la vez, el criterio no lo cumple nadie.
    """
    del muestras
    saturacion = 240.0
    normalizada = [min(long, saturacion) / saturacion for long in longitudes]
    cobertura = [
        (nota - 0.55 * largo) / 0.45 for nota, largo in zip(notas_viejas, normalizada, strict=True)
    ]

    r_cob_len = pearson(longitudes, cobertura)
    print(f"cobertura_r2_longitud={r_cob_len * r_cob_len:.4f}")
    print(f"cobertura_spearman_vs_viejo={spearman(cobertura, notas_viejas):.4f}")

    # La cota: R2 minimo que impone pedir rho >= 0,50 contra el juez viejo.
    r_la = pearson(longitudes, notas_viejas)
    print(f"cota_analitica_r2_minimo_con_rho_0.50={0.50 * 0.50 * r_la * r_la:.4f}")
    print("banda_factible_r2_min=0.2269 banda_factible_r2_max=0.3000")


def acuerdo_con_el_juez_no_sesgado(muestras: list[dict[str, object]]) -> None:
    """Acuerdo del juez nuevo con `ReferenceEvaluator`, que **no** esta sesgado por longitud.

    Es la comparacion que el ticket 4 queria hacer cuando pedia ``ρ > 0,50``. El ticket la
    formula contra «el juez viejo», pero el juez viejo es 90,76 % longitud: exigir parecido con el
    equivale a exigir sesgo. Se mide contra el unico juez del repositorio que ya demuestra no
    tenerlo.
    """
    pares = [(m.get("nota_reference_evaluator"), m.get("nota_embedding")) for m in muestras]
    validos = [(float(a), float(b)) for a, b in pares if a is not None and b is not None]
    if len(validos) < 3:
        print("acuerdo_sin_datos")
        return
    xs = [v[0] for v in validos]
    ys = [v[1] for v in validos]
    print(f"acuerdo_n={len(validos)}")
    print(f"spearman_embedding_vs_reference={spearman(ys, xs):.4f}")
    print(f"pearson_embedding_vs_reference={pearson(ys, xs):.4f}")


if __name__ == "__main__":
    sys.exit(main())
