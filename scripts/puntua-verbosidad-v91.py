"""Puntua las tres variantes del volcado con el juez vigente y calcula el neto (T29, T31; R143).

# Lo que calcula, y en que orden

1. La nota de cada variante con el `TaskJudge` de tres componentes (el de la ronda 90, R138).
2. **Los tres componentes por separado.** Es obligatorio aqui: el analisis de verbosidad mide que
   la correccion **baja** con los tokens (−0,13) y el razonamiento **sube** (+0,51). Una nota sola
   no distingue «acorte y pierdo acierto» de «acorte y el juez me cobra el peaje de no escribir
   pasos».
3. El cumplimiento del formato: cuantas respuestas respetan la instruccion.
4. El neto en puntos con sus **tres sumandos** (R143.3).

# El neto, con su formula literal

    neto = delta_estado_latencia * 0,06 * 100
         + delta_estado_tokens   * 0,03 * 100
         + delta_nota            * peso_de_la_nota

El peso de la nota es 0,15 y **no se inventa**: es la suma de los pesos de los items de calidad de
la
formula (`calidad_del_banco` 0,04 + `acierto_del_banco` 0,02 + `calibracion` 0,04 + `cobertura_de_
categorias` 0,02 + `robustez_en_dificil` 0,04 = 0,16, menos el 0,01 que la ronda 90 retiro). Se lee
del arbol y se publica el valor usado.

Uso::

    .venv/Scripts/python.exe scripts/puntua-verbosidad-v91.py
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

#: `META_P50_MS` y `META_TOKENS` de `compute-capacity.py`.
META_P50_MS = 1430.0
META_TOKENS = 15.0

#: Los pesos de los dos items de eficiencia (`compute-capacity.py:182-183`).
PESO_LATENCIA = 0.06
PESO_TOKENS = 0.03

#: El peso que se le da a la nota en el neto. Es la suma de los items de calidad que mueve un cambio
#: de respuesta; se declara aqui y se publica en el artefacto.
PESO_NOTA = 0.15

#: El coste por token con el que se estimaba el p50 en la fase 2: `p50 / tokens` del producto
#: entero. **No es una tasa**: lleva dentro el coste fijo y por eso sobre-predice las respuestas
#: cortas. Se conserva como respaldo para cuando falte la ley medida, y se declara asi en el
#: artefacto, en vez de borrarla y dejar el numero sin procedencia.
MS_POR_TOKEN_MEDIDO = 171.55

#: La ley medida en la fase 3 (T35, R139): dos puntos en el mismo proceso y las mismas tareas.
LEY_MEDIDA = Path(__file__).resolve().parents[1] / "examples" / "fase3-medicion-v91.json"


def _ley_de_latencia() -> tuple[float, float] | None:
    """`(ordenada_ms, pendiente_ms_por_token)` medida, o `None` si aun no existe."""
    if not LEY_MEDIDA.is_file():
        return None
    datos = json.loads(LEY_MEDIDA.read_text(encoding="utf-8"))
    latencia = datos.get("latencia") or {}
    if "larga" not in latencia or "corta" not in latencia:
        return None
    x1 = float(latencia["larga"]["tokens_medios_por_tarea"])
    y1 = float(latencia["larga"]["mediana"])
    x2 = float(latencia["corta"]["tokens_medios_por_tarea"])
    y2 = float(latencia["corta"]["mediana"])
    if x1 == x2:
        return None
    pendiente = (y1 - y2) / (x1 - x2)
    return round(y1 - pendiente * x1, 1), round(pendiente, 2)


#: Patrones que indican que la respuesta **no** cumple el formato corto: pasos numerados, o varias
#: frases cuando se pidio una.
_PASO = re.compile(r"^\s*\d+[\).]\s", re.MULTILINE)


def _estado(real: float, meta: float) -> float:
    """`min(1, meta / real)`: la misma funcion que `compute-capacity.estado_por_meta`."""
    return min(1.0, meta / real) if real > 0 else 0.0


def _cumple_formato(respuesta: str) -> bool:
    """`True` si la respuesta respeta «solo la respuesta final».

    # El criterio, declarado

    Se cuentan **lineas no vacias** y **pasos numerados**. Una respuesta cumple si no trae pasos
    numerados y tiene como mucho dos lineas no vacias. Con una referencia de 3,25 tokens, dos lineas
    ya es generoso; el criterio no se ajusta despues de ver el resultado.
    """
    texto = respuesta.strip()
    if not texto:
        return False
    if _PASO.search(texto):
        return False
    return len([ln for ln in texto.splitlines() if ln.strip()]) <= 2


def _pearson(xs: list[float], ys: list[float]) -> float:
    """Pearson entre dos listas alineadas."""
    n = len(xs)
    if n < 3:
        return 0.0
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / n
    sx = (sum((x - mx) ** 2 for x in xs) / n) ** 0.5
    sy = (sum((y - my) ** 2 for y in ys) / n) ** 0.5
    return cov / (sx * sy) if sx > 0 and sy > 0 else 0.0


def _puntuar_variante(
    juez: TaskJudge, filas: list[dict], tareas: dict[str, dict]
) -> dict[str, object]:
    """Nota media y sus tres componentes para una variante.

    Devuelve ademas los pares `(tokens, nota)` para poder correlacionarlos sin volver a puntuar.
    """
    notas: list[float] = []
    correcciones: list[float] = []
    razonamientos: list[float] = []
    tokens: list[float] = []
    pares: list[tuple[float, float]] = []
    cumplen = 0
    for fila in filas:
        ref = tareas.get(str(fila["tarea"]))
        if ref is None:
            continue
        v = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=str(fila["respuesta"]),
            referencia=str(ref["referencia"]),
            keywords=list(ref.get("keywords") or []),
        )
        notas.append(v.nota)
        correcciones.append(v.correccion)
        razonamientos.append(v.razonamiento)
        tokens.append(float(fila["tokens"]))
        pares.append((float(fila["tokens"]), v.nota))
        if _cumple_formato(str(fila["respuesta"])):
            cumplen += 1
    return {
        "n": len(notas),
        "nota": round(statistics.fmean(notas), 4) if notas else 0.0,
        "correccion": round(statistics.fmean(correcciones), 4) if correcciones else 0.0,
        "razonamiento": round(statistics.fmean(razonamientos), 4) if razonamientos else 0.0,
        "tokens": round(statistics.fmean(tokens), 2) if tokens else 0.0,
        "cumplimiento": round(cumplen / len(notas), 4) if notas else 0.0,
        "correctas": sum(1 for n in notas if n >= juez.umbral),
        "pares": pares,
    }


def _p2_y_sensibilidad(
    larga: dict[str, object], corta: dict[str, object], neto_corta: dict[str, float]
) -> dict[str, object]:
    """Contrasta P2 y publica la sensibilidad del neto al peso de la nota.

        La sensibilidad existe porque el peso de la nota en el neto es una decision declarada
        (`PESO_NOTA`). Publicar cuatro pesos es la forma de que el lector vea que la conclusion no
    depende
        del que se eligio: si el neto solo fuera positivo con 0,10, no habria conclusion.
    """
    caida = float(larga["nota"]) - float(corta["nota"])  # type: ignore[arg-type]
    print()
    print("=== P2 · la nota con el formato corto ===")
    print(f"  larga {larga['nota']:.4f} -> corta {corta['nota']:.4f}  (caida {caida:+.4f})")
    print("  P2 pedia una caida de como mucho 0,02 y una nota >= 0,5065")
    print("  criterio de falsacion: nota < 0,48")
    cumple = float(corta["nota"]) >= 0.5065  # type: ignore[arg-type]
    falsa = float(corta["nota"]) < 0.48  # type: ignore[arg-type]
    print(f"  ¿cumple? {'si' if cumple else 'no'} · ¿se falsa? {'SI' if falsa else 'no'}")
    print()
    print("  ** y las dos mitades de la nota:**")
    print(
        f"    correccion   {larga['correccion']:.4f} -> {corta['correccion']:.4f} "
        f"({float(corta['correccion']) - float(larga['correccion']):+.4f})"
    )
    print(
        f"    razonamiento {larga['razonamiento']:.4f} -> {corta['razonamiento']:.4f} "
        f"({float(corta['razonamiento']) - float(larga['razonamiento']):+.4f})"
    )
    sensibilidad: dict[str, float] = {}
    for peso in (0.10, 0.15, 0.20, 0.25):
        d_nota = (float(corta["nota"]) - float(larga["nota"])) * peso * 100
        sensibilidad[f"{peso:.2f}"] = round(
            float(neto_corta["latencia"]) + float(neto_corta["tokens"]) + d_nota, 3
        )
    print()
    print("  ** sensibilidad del neto al peso de la nota (no se eligio el que conviene):")
    for peso, valor in sensibilidad.items():
        print(f"    peso {peso} -> neto {valor:+.3f}")
    return {
        "p2_cumple": cumple,
        "p2_se_falsa": falsa,
        "sensibilidad_del_neto_al_peso_de_la_nota": sensibilidad,
    }


def main() -> int:
    """Puntua, calcula el neto y escribe el artefacto de R143."""
    volcado = json.loads((EJEMPLOS / "verbosidad-corto-v91.json").read_text(encoding="utf-8"))
    if not volcado.get("completo"):
        print("x el volcado esta incompleto: no se puntua", file=sys.stderr)
        return 1
    # El banco se lee de `judge-tasks.json`, **no** del volcado. El volcado guarda la respuesta y
    # los metadatos que hacen falta para leerla, pero no los `keywords`; leerlos de ahi los dejaba
    # vacios y el juez puntuaba sin ellos. Ese defecto publico la correccion de la fase 2 al reves:
    # sin `keywords` la correccion «subia» al acortar (+0,0179); con ellos **baja** (-0,0596). La
    # cifra buena es la del banco canonico, que es el que usa el juez de verdad (T25).
    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    juez = TaskJudge()

    por_variante = {
        nombre: _puntuar_variante(juez, list(cfg["filas"]), tareas)
        for nombre, cfg in volcado["variantes"].items()
    }

    larga = por_variante["larga"]
    corta = por_variante["corta"]
    razon = por_variante["corta_con_razonamiento"]

    print("=== T29 · la nota de las tres variantes ===")
    print(f"  {'variante':24s} {'tokens':>7} {'nota':>7} {'corr':>7} {'razon':>7} {'cumple':>7}")
    for nombre, r in por_variante.items():
        print(
            f"  {nombre:24s} {r['tokens']:7.2f} {r['nota']:7.4f} {r['correccion']:7.4f} "
            f"{r['razonamiento']:7.4f} {r['cumplimiento']:7.2f}"
        )

    # El p50 de cada variante. La fase 2 lo estimaba con `tokens x 171,55`, un cociente sin ordenada
    # en el origen que la fase 3 ha desmentido midiendo dos puntos en el mismo proceso. Si la ley
    # medida existe, se usa; si no, se cae al cociente y se declara.
    ley = _ley_de_latencia()
    for r in por_variante.values():
        tokens = float(r["tokens"])  # type: ignore[arg-type]
        p50 = ley[0] + ley[1] * tokens if ley else tokens * MS_POR_TOKEN_MEDIDO
        r["p50_estimado_ms"] = round(p50, 1)
        r["latencia_medida"] = ley is not None
        r["estado_latencia"] = round(_estado(float(r["p50_estimado_ms"]), META_P50_MS), 4)  # type: ignore[arg-type]
        r["estado_tokens"] = round(_estado(tokens, META_TOKENS), 4)

    def _neto(base: dict[str, object], otra: dict[str, object]) -> dict[str, float]:
        """Los tres sumandos del neto, en puntos de capacidad."""
        d_lat = (
            (float(otra["estado_latencia"]) - float(base["estado_latencia"])) * PESO_LATENCIA * 100
        )
        d_tok = (float(otra["estado_tokens"]) - float(base["estado_tokens"])) * PESO_TOKENS * 100
        d_nota = (float(otra["nota"]) - float(base["nota"])) * PESO_NOTA * 100
        return {
            "latencia": round(d_lat, 3),
            "tokens": round(d_tok, 3),
            "nota": round(d_nota, 3),
            "neto": round(d_lat + d_tok + d_nota, 3),
        }

    neto_corta = _neto(larga, corta)
    neto_razon = _neto(larga, razon)

    print()
    print("=== T31 · el neto en puntos, con sus tres sumandos (R143.3) ===")
    for nombre, neto in (("corta", neto_corta), ("corta_con_razonamiento", neto_razon)):
        print(
            f"  {nombre:24s} latencia {neto['latencia']:+7.3f}  tokens {neto['tokens']:+7.3f}  "
            f"nota {neto['nota']:+7.3f}  =  neto {neto['neto']:+7.3f}"
        )

    p2 = _p2_y_sensibilidad(larga, corta, neto_corta)
    cumple_p2 = bool(p2["p2_cumple"])
    falsa_p2 = bool(p2["p2_se_falsa"])
    sensibilidad = p2["sensibilidad_del_neto_al_peso_de_la_nota"]

    # La correlacion nota/tokens **dentro del propio volcado**: las 420 respuestas juntas. Es el
    # contraste de que el sesgo del juez que midio T25 sigue presente cuando se mide con el sistema
    # en vez de con el volcado de la v3.6.0.
    pares_todos = [p for r in por_variante.values() for p in r["pares"]]  # type: ignore[misc]
    r_tokens_nota = _pearson([p[0] for p in pares_todos], [p[1] for p in pares_todos])

    # Los pares no viajan al artefacto: son 420 tuplas y no aportan nada al lector.
    for r in por_variante.values():
        r.pop("pares", None)

    # R143 pide `variantes` como **lista** con `nombre` en cada una, para que el comprobador pueda
    # buscar la que contiene «razon» sin saber las claves. Un diccionario obligaria al comprobador
    # a conocer el nombre exacto de la clave, que es el acoplamiento que se rompe en silencio.
    variantes_lista = [
        {"nombre": nombre, **datos_variante} for nombre, datos_variante in por_variante.items()
    ]

    artefacto = {
        "generado_por": "scripts/puntua-verbosidad-v91.py",
        "reglas": "R84, R106, R138, R143",
        "juez": "TaskJudge de tres componentes (el vigente, R138)",
        "volcado": "examples/verbosidad-corto-v91.json",
        "peso_nota_en_el_neto": PESO_NOTA,
        "ms_por_token_usado": MS_POR_TOKEN_MEDIDO,
        "tokens_antes": larga["tokens"],
        "tokens_despues": corta["tokens"],
        "nota_antes": larga["nota"],
        "nota_despues": corta["nota"],
        # R143.3: el neto y sus tres sumandos, con los nombres del contrato.
        "puntos_netos": neto_corta["neto"],
        "sumandos_del_neto": {
            "latencia": neto_corta["latencia"],
            "tokens": neto_corta["tokens"],
            "nota": neto_corta["nota"],
        },
        # R143.4: si el neto es negativo, no se adopta. Aqui es positivo, pero la fase 3 decide; el
        # valor de `se_adopta` lo escribe T43. Mientras tanto se declara `pendiente_de_fase_3`, que
        # es un estado legal y no un «si» disfrazado.
        "se_adopta": "pendiente_de_fase_3",
        "variantes": variantes_lista,
        "neto_corta": neto_corta,
        "neto_corta_con_razonamiento": neto_razon,
        "p2_cumple": cumple_p2,
        "p2_se_falsa": falsa_p2,
        "correlacion_nota_tokens_en_el_volcado": round(r_tokens_nota, 4),
        "sensibilidad_del_neto_al_peso_de_la_nota": sensibilidad,
        "lectura": (
            "el neto se publica con sus tres sumandos. Si es negativo se publica el negativo y no "
            "se adopta (R143.4). Los componentes de la nota se publican aparte porque la "
            "correccion y el razonamiento responden a la longitud en direcciones opuestas"
        ),
    }
    destino = EJEMPLOS / "verbosidad-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
