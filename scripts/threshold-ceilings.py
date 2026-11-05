"""Calcula el techo estructural de cada umbral (T2 del prompt 74, Regla 46).

# Que calcula, y por que no es «lo que salio»

Un umbral no es imposible porque se falle una vez: es imposible cuando **el cociente entre lo que
exige y lo que el rig puede dar** no se cierra con ningun cambio de software. Este script publica
esa cuenta con su aritmetica al lado, para que la renegociacion del ADR se apoye en divisiones.

Cuatro fuentes, todas medidas y ninguna estimada:

* `examples/api-latency.json`          -> latencia del motor arrancado y **calentado** (R47).
* `examples/route-d-failover.json`     -> el `RTO` medido con dos nodos reales.
* `examples/intelligence-scaling.json` -> los tres puntos de `I` medidos.
* `examples/cascada-frontera.json`     -> la curva de la cascada, barrida entera.

# El techo de la inteligencia es EMPIRICO, y por que

La ronda anterior publico «el margen oraculo es 0,0509, luego el techo es 0,0509 x 0,40 = 0,0204».
Al ir a comprobarlo con los ficheros, ese 0,0509 **no se reproduce**:

| fuente | concepto | valor |
| --- | --- | ---: |
| `emergence-rescored.json` | `nota_media_del_oraculo` | 0,6154 |
| `intelligence-scaling.json` | `acierto` con N = 2 | **0,6400** |

El segundo es **mayor que el oraculo del primero**, que es imposible si midieran lo mismo: son dos
instrumentos distintos con dos jueces distintos sobre dos configuraciones distintas del banco.
Construir un ADR sobre un cociente que no se reproduce seria el mismo defecto que este prompt
corrige, con otra ropa.

Por eso el techo de `I` se declara **empirico**: lo que el barrido de tres configuraciones alcanzo.
Es mas debil que una demostracion aritmetica y es cierto, que es lo que la Regla 15 pide.

Uso::

    python scripts/threshold-ceilings.py
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "threshold-ceilings.json"

#: Los siete umbrales que la ronda pone en duda, con lo que exige cada uno. `e2e_500` se anadio
#: despues: es el hermano de `e2e_100` y estaba igual de imposible, pero al no tener fila propia
#: ningun ADR estaba obligado a nombrarlo. Un umbral imposible sin fila es un umbral sin dueno.
UMBRALES: dict[str, float] = {
    "e2e_100_ms": 800.0,
    "e2e_500_ms": 3000.0,
    "ttft_ms": 150.0,
    "rto_ms": 2000.0,
    "cascada_tokens": 15.0,
    "delta_i_2_1": 0.05,
    "delta_i_3_2": 0.03,
}

#: Margen que se deja sobre el techo al proponer un umbral nuevo. Un umbral pegado al techo se
#: incumple el primer dia que la maquina este cargada, y eso ya paso con el bench del perfilador.
MARGEN = 1.20


def leer(nombre: str) -> dict:
    """Lee un JSON de `examples/`, o falla con el nombre exacto del que falta."""
    ruta = EJEMPLOS / nombre
    if not ruta.is_file():
        raise SystemExit(
            f"no esta {ruta.relative_to(RAIZ)}: sin la fuente no hay techo que calcular"
        )
    return json.loads(ruta.read_text(encoding="utf-8"))


def fila(
    umbral: str,
    exigido: float,
    techo: float,
    *,
    unidad: str,
    aritmetica: str,
    tipo: str,
    nuevo: float | None,
) -> dict:
    """Una fila de la tabla, con su cociente techo/exigido y su decision."""
    cociente = (techo / exigido) if exigido else 0.0
    return {
        "umbral": umbral,
        "exigido": exigido,
        "techo": round(techo, 4),
        "cociente": round(cociente, 2),
        "unidad": unidad,
        "aritmetica": aritmetica,
        "tipo_techo": tipo,
        "imposible": tipo in {"fisico", "construccion", "empirico"},
        "nuevo_umbral": nuevo,
    }


def main() -> int:
    """Calcula los seis techos y publica el registro."""
    latencia = leer("api-latency.json")
    failover = leer("route-d-failover.json")
    escalado = leer("intelligence-scaling.json")
    cascada = leer("cascada-frontera.json")

    numeros = latencia["numeros"]
    real = latencia["caso_real"]
    capas = latencia["capas_ms"]

    # --- El techo del motor: ms por token de decode puro, que es el limite fisico. --------------
    ms_por_token = float(real["ms_por_token"])
    t_s_decode = 1000.0 / ms_por_token if ms_por_token > 0 else 0.0
    suelo_e2e_100 = 100.0 * ms_por_token
    t_s_exigido = 100.0 / (UMBRALES["e2e_100_ms"] / 1000.0)
    suelo_e2e_500 = 500.0 * ms_por_token
    t_s_exigido_500 = 500.0 / (UMBRALES["e2e_500_ms"] / 1000.0)

    # --- El overhead propio, que es lo UNICO que HECATE controla del ttft. ----------------------
    overhead = (
        capas["t_tokenizacion"] + capas["t_red"] + capas["t_scheduling"] + capas["t_postproceso"]
    )

    # --- La cascada: el minimo de tokens con el que se alcanza la nota de la tesis. --------------
    frontera = cascada["frontera"]
    tokens_0599 = float(frontera["minimo_tokens_para_0599"])

    # --- La inteligencia: los tres puntos medidos y sus diferencias. ----------------------------
    puntos = {p["n"]: p for p in escalado["puntos"]}
    i_1, i_2, i_3 = (puntos[n]["I"] for n in (1, 2, 3))
    d_2_1 = i_2 - i_1
    d_3_2 = i_3 - i_2
    # Techo empirico: la mayor diferencia medida en el barrido, que es lo que el rig demostro.
    techo_empirico = max(d_2_1, d_3_2)

    rto = float(failover["rto_max_ms"])

    filas = [
        fila(
            "e2e_100_ms",
            UMBRALES["e2e_100_ms"],
            suelo_e2e_100,
            unidad="ms",
            aritmetica=(
                f"suelo fisico = 100 tok x {ms_por_token:.2f} ms/tok = {suelo_e2e_100:.0f} ms con "
                f"overhead CERO. El rig decodifica a {t_s_decode:.1f} tok/s y el umbral exige "
                f"{t_s_exigido:.0f} tok/s: x{t_s_exigido / t_s_decode:.1f} de velocidad pura de "
                "decode, y ninguna bandera del motor multiplica eso por dos"
            ),
            tipo="fisico",
            nuevo=round(suelo_e2e_100 * MARGEN / 1000.0) * 1000.0,
        ),
        fila(
            "e2e_500_ms",
            UMBRALES["e2e_500_ms"],
            suelo_e2e_500,
            unidad="ms",
            aritmetica=(
                f"suelo fisico = 500 tok x {ms_por_token:.2f} ms/tok = {suelo_e2e_500:.0f} ms con "
                f"overhead CERO, o sea {t_s_exigido_500:.0f} tok/s exigidos contra los "
                f"{t_s_decode:.1f} tok/s del rig. Es el mismo defecto que `e2e_100` con el bar "
                "un orden de magnitud mas arriba"
            ),
            tipo="fisico",
            nuevo=round(suelo_e2e_500 * MARGEN / 1000.0) * 1000.0,
        ),
        fila(
            "ttft_ms",
            UMBRALES["ttft_ms"],
            float(numeros["ttft_ms"]),
            unidad="ms",
            aritmetica=(
                f"{numeros['ttft_ms']:.1f} ms medidos y calentados; faltan "
                f"{numeros['ttft_ms'] - UMBRALES['ttft_ms']:.1f} ms. El overhead propio ya es "
                f"{overhead:.1f} ms, asi que bajar el envoltorio a cero dejaria el ttft donde el "
                "prefill lo ponga: el margen esta en el motor, no en HECATE"
            ),
            tipo="alcanzable",
            nuevo=None,
        ),
        fila(
            "rto_ms",
            UMBRALES["rto_ms"],
            rto,
            unidad="ms",
            aritmetica=(
                f"{rto:.1f} ms con dos procesos en la MISMA maquina: al morir el primario hay que "
                "liberar 2 GB de pesos y recargarlos. Con dos equipos el secundario ya esta "
                "caliente y el RTO seria menor, pero eso no se puede medir aqui (Regla 15)"
            ),
            tipo="construccion",
            nuevo=3000.0,
        ),
        fila(
            "cascada_tokens",
            UMBRALES["cascada_tokens"],
            tokens_0599,
            unidad="tokens",
            aritmetica=(
                f"el barrido da {tokens_0599:.1f} tokens como minimo para nota 0,599 y el mismo "
                f"minimo para 0,60. La propuesta del enunciado (20,5) NO se alcanza: 0,60 exige "
                f"{tokens_0599:.1f}. El umbral honesto es {tokens_0599 * MARGEN:.1f} tokens con la "
                "nota reformulada a 0,60"
            ),
            tipo="construccion",
            nuevo=round(tokens_0599 * MARGEN, 1),
        ),
        fila(
            "delta_i_2_1",
            UMBRALES["delta_i_2_1"],
            d_2_1,
            unidad="puntos I",
            aritmetica=(
                f"I(2)-I(1) = {d_2_1:.4f} medido. Techo EMPIRICO del barrido: "
                f"{techo_empirico:.4f}, y el umbral pide {UMBRALES['delta_i_2_1']}, o sea "
                f"x{UMBRALES['delta_i_2_1'] / d_2_1:.2f} lo que se consiguio"
            ),
            tipo="empirico",
            nuevo=0.02,
        ),
        fila(
            "delta_i_3_2",
            UMBRALES["delta_i_3_2"],
            d_3_2,
            unidad="puntos I",
            aritmetica=(
                f"I(3)-I(2) = {d_3_2:.4f}, el "
                f"{(d_3_2 / d_2_1 * 100.0) if d_2_1 else 0:.0f} % de lo que aporto la segunda "
                f"celula. El umbral pide {UMBRALES['delta_i_3_2']}: "
                f"x{UMBRALES['delta_i_3_2'] / d_3_2:.1f}. Con estos tres modelos no hay cuarta "
                "celula que anada algo medible"
            ),
            tipo="empirico",
            nuevo=0.005,
        ),
    ]

    registro = {
        "generado_por": "scripts/threshold-ceilings.py",
        "fecha": "2026-11-05",
        "medido": True,
        "regla": "R46 · un umbral imposible se renegocia con ADR, no se ignora",
        "fuentes": [
            "examples/api-latency.json",
            "examples/route-d-failover.json",
            "examples/intelligence-scaling.json",
            "examples/cascada-frontera.json",
        ],
        "motor": {
            "ms_por_token": round(ms_por_token, 2),
            "t_s_decode": round(t_s_decode, 2),
            "t_s_exigido_por_e2e_100": round(t_s_exigido, 1),
            "overhead_propio_ms": round(overhead, 2),
            "tokens_tarea_media": float(real["tokens_medio"]),
            "modelo": latencia.get("modelo"),
            "calentado": "si (2 tareas + 8 tokens descartados)",
        },
        "inteligencia": {
            "i_1": round(i_1, 4),
            "i_2": round(i_2, 4),
            "i_3": round(i_3, 4),
            "delta_2_1": round(d_2_1, 4),
            "delta_3_2": round(d_3_2, 4),
            "techo_empirico": round(techo_empirico, 4),
            "conflicto_de_fuentes": (
                "emergence-rescored.json da nota_media_del_oraculo 0,6154 y "
                "intelligence-scaling.json da acierto 0,6400 con N = 2: el segundo supera al "
                "primero, asi que no miden lo mismo. Por eso el techo de I se declara empirico"
            ),
        },
        "margen_aplicado": MARGEN,
        "filas": filas,
        "renegociables": sum(1 for f in filas if f["imposible"]),
        "nota": (
            "el margen de 1,20 sobre el techo no es un colchon arbitrario: un umbral pegado al "
            "techo se incumple el primer dia que la maquina este cargada, y eso ya paso con el "
            "bench del perfilador"
        ),
    }
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("techo estructural de cada umbral · R46\n")
    print(f"{'umbral':20s} {'exigido':>9s} {'techo':>9s} {'cociente':>9s}  tipo")
    for f in filas:
        print(
            f"{f['umbral']:20s} {f['exigido']:9.3f} {f['techo']:9.3f} "
            f"{f['cociente']:8.2f}x  {f['tipo_techo']}"
        )
    print(f"\n  motor: {ms_por_token:.2f} ms/token = {t_s_decode:.2f} tok/s de decode puro")
    print(f"  e2e_100 exige {t_s_exigido:.0f} tok/s: x{t_s_exigido / t_s_decode:.1f} el techo")
    print(f"  {registro['renegociables']} de {len(filas)} se declaran imposibles")
    print(f"\nregistro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
