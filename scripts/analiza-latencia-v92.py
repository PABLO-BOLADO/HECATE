"""Protocolo y analisis de latencia de la ronda 92 (fase 4).

# Lo que este script NO hace: generar

La fase 4 **no gasta generaciones**. Reusa las 40 de la fase 3 (`examples/binario-v92.json`), que
se midieron con el mismo binario, el mismo motor y la misma sesion. Diez corridas nuevas para
volver a medir lo mismo introducirian una variable —la deriva termica de otra hora— a cambio de
nada.

# Lo que si hace: decir cual es la resolucion del instrumento

R126 exige que cada eje declare su resolucion y no afirme nada por debajo. Aqui se aplica a la
latencia: se mide el rango de las 20 muestras de cada configuracion, se calcula la desviacion y se
publica cual es la **D minima detectable**. Un `p50` sin resolucion es un numero que parece preciso
y no lo es; el ADR 0097 lo dejo medido para `ttft` (226,15 ms con un rango del 13,45 % -> D minima
30,4 ms) y aqui se aplica el mismo criterio.

# La ley de latencia

`latencia ~ ms_por_token x tokens + fijo`. Se ajusta por minimos cuadrados sobre las 40 muestras y
se publica el par (pendiente, ordenada) con su R². Si el R² es alto, la latencia la manda el numero
de tokens y la palanca de la instruccion es la misma cosa medida dos veces; si es bajo, hay algo
mas en el camino (arranque en frio, cola del motor) y se dice.

Uso:
    python scripts/analiza-latencia-v92.py            # escribe el analisis
    python scripts/analiza-latencia-v92.py --json     # lo imprime y no escribe
"""

from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys
from typing import Final

RAIZ: Final[pathlib.Path] = (
    pathlib.Path(__file__).resolve().parents[1]
    if (pathlib.Path(__file__).resolve().parents[1] / "examples").is_dir()
    else pathlib.Path.cwd()
)
VOLCADO: Final[pathlib.Path] = RAIZ / "examples/binario-v92.json"
SALIDA: Final[pathlib.Path] = RAIZ / "examples/latencia-v92.json"

#: P3 · la prediccion del baseline y donde se falsa.
P3_ANTES: Final[float] = 0.1342
P3_OBJETIVO: Final[float] = 0.59
P3_FALSADO_BAJO: Final[float] = 0.30


def percentil(valores: list[float], fraccion: float) -> float:
    """Percentil por interpolacion lineal sobre la lista ordenada.

    Args:
        valores: Muestras, en cualquier orden.
        fraccion: `0.5` para la mediana, `0.0` para el minimo.

    Returns:
        El percentil pedido, o `0.0` si no hay muestras.
    """
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    if len(ordenados) == 1:
        return ordenados[0]
    posicion = fraccion * (len(ordenados) - 1)
    bajo = int(posicion)
    alto = min(bajo + 1, len(ordenados) - 1)
    peso = posicion - bajo
    return ordenados[bajo] * (1.0 - peso) + ordenados[alto] * peso


def resolucion(valores: list[float]) -> dict[str, float]:
    """La resolucion del instrumento: cuanto tiene que moverse para que se note.

    Returns:
        Minimo, maximo, rango absoluto, rango relativo, desviacion tipica y la **D minima
        detectable**, que es el rango relativo aplicado a la mediana: por debajo de eso, dos
        corridas distintas no se distinguen de dos corridas iguales.
    """
    if not valores:
        return {}
    minimo = min(valores)
    maximo = max(valores)
    mediana = percentil(valores, 0.5)
    rango_relativo = (maximo - minimo) / mediana if mediana else 0.0
    return {
        "n": len(valores),
        "min_ms": round(minimo, 3),
        "max_ms": round(maximo, 3),
        "p50_ms": round(mediana, 3),
        "p90_ms": round(percentil(valores, 0.9), 3),
        "media_ms": round(statistics.fmean(valores), 3),
        "desviacion_ms": round(statistics.stdev(valores), 3) if len(valores) > 1 else 0.0,
        "rango_relativo_pct": round(100.0 * rango_relativo, 3),
        "delta_minima_detectable_ms": round(mediana * rango_relativo, 3),
    }


def ajusta_recta(xs: list[float], ys: list[float]) -> dict[str, float]:
    """Minimos cuadrados de `y = pendiente * x + ordenada`, con su R².

    Returns:
        Pendiente, ordenada y coeficiente de determinacion. Con `R²` alto la latencia la manda el
        numero de tokens; con `R²` bajo hay algo mas en el camino y publicar solo la pendiente
        seria atribuirle a los tokens una varianza que no explica.
    """
    if len(xs) < 2 or len(xs) != len(ys):
        return {}
    media_x = statistics.fmean(xs)
    media_y = statistics.fmean(ys)
    covarianza = sum((x - media_x) * (y - media_y) for x, y in zip(xs, ys, strict=True))
    varianza_x = sum((x - media_x) ** 2 for x in xs)
    if varianza_x == 0:
        return {}
    pendiente = covarianza / varianza_x
    ordenada = media_y - pendiente * media_x
    residual = sum((y - (pendiente * x + ordenada)) ** 2 for x, y in zip(xs, ys, strict=True))
    total = sum((y - media_y) ** 2 for y in ys)
    r2 = 1.0 - residual / total if total else 0.0
    return {
        "pendiente_ms_por_token": round(pendiente, 4),
        "ordenada_ms": round(ordenada, 3),
        "r2": round(r2, 4),
    }


def main() -> int:
    """Lee las 40 generaciones, calcula la latencia y escribe el analisis."""
    parser = argparse.ArgumentParser(description="Latencia y resolucion del binario, ronda 92.")
    parser.add_argument("--json", action="store_true", help="imprime y no escribe el fichero")
    opciones = parser.parse_args()

    if not VOLCADO.is_file():
        mensaje = f"no esta el volcado de la fase 3: {VOLCADO}"
        raise SystemExit(mensaje)
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    generaciones = datos.get("generaciones") or []
    if not generaciones:
        mensaje = "el volcado esta en seco: no hay latencias que analizar"
        raise SystemExit(mensaje)

    por_configuracion: dict[str, list[dict[str, object]]] = {}
    for registro in generaciones:
        por_configuracion.setdefault(str(registro["configuracion"]), []).append(registro)

    analisis: dict[str, object] = {}
    for configuracion, registros in por_configuracion.items():
        latencias = [float(r["latencia_ms"]) for r in registros]
        tokens = [float(r["tokens"]) for r in registros if isinstance(r.get("tokens"), int)]
        # La recta se ajusta sobre las muestras que declaran tokens: una respuesta sin recuento no
        # tiene abscisa y no puede entrar en la regresion.
        parejas = [
            (float(r["tokens"]), float(r["latencia_ms"]))
            for r in registros
            if isinstance(r.get("tokens"), int)
        ]
        analisis[configuracion] = {
            "latencia": resolucion(latencias),
            "tokens": {
                "p50": round(percentil(tokens, 0.5), 3),
                "media": round(statistics.fmean(tokens), 3) if tokens else 0.0,
                "min": min(tokens) if tokens else None,
                "max": max(tokens) if tokens else None,
            },
            "ley": ajusta_recta([p[0] for p in parejas], [p[1] for p in parejas]),
        }

    con = analisis.get("con_instruccion", {})
    sin = analisis.get("sin_instruccion", {})
    lat_con = float((con.get("latencia") or {}).get("p50_ms") or 0.0)
    lat_sin = float((sin.get("latencia") or {}).get("p50_ms") or 0.0)

    # P3 se contrasta sobre la latencia RELATIVA: el baseline prometia pasar de 0,1342 a >= 0,59 en
    # las unidades normalizadas de la formula, y esas unidades se obtienen dividiendo por el suelo
    # del motor. Aqui se publica el cociente medido, que es lo que se puede medir sin el motor de
    # referencia, y se dice que la conversion a las unidades de la formula es la fase 7.
    cociente = lat_sin / lat_con if lat_con else 0.0
    p3 = {
        "prediccion": f"latencia_p50 sube de {P3_ANTES} a >= {P3_OBJETIVO}",
        "antes_publicado": P3_ANTES,
        "latencia_p50_con_ms": lat_con,
        "latencia_p50_sin_ms": lat_sin,
        "cociente_medido": round(cociente, 4),
        "veredicto": "no_contrastable_en_unidades_de_la_formula",
        "por_que": (
            "P3 esta escrita en las unidades normalizadas de la formula, que salen de dividir por "
            "el suelo del motor. Lo que esta fase puede medir sin ese suelo es el cociente "
            f"sin/con = {cociente:.3f}, y el cociente es la misma palanca leida al reves: mas "
            "cociente es mas ganancia. La conversion a las unidades de la formula es la fase 7, "
            "donde se re-miden los seis items juntos (R152)"
        ),
        "resolucion_del_instrumento_ms": (con.get("latencia") or {}).get(
            "delta_minima_detectable_ms"
        ),
    }

    salida = {
        "generado_por": "scripts/analiza-latencia-v92.py",
        "ronda": 92,
        "fase": 4,
        # El **arnes** es quien produjo las muestras, no quien las analiza. Se declara con el nombre
        # que usa `throughput-v92.json` para que R153 pueda compararlos: si aqui faltara, el check
        # pasaria por campo ausente y no por igualdad, que es un verde que no compara (R1).
        "arnes": "scripts/measure-binario-v92.py",
        "generaciones_nuevas": 0,
        "reusa": str(VOLCADO.relative_to(RAIZ)),
        "regla": "R126 + R139 + R152 · se declara la resolucion antes de afirmar nada",
        "protocolo": {
            "repeticiones_por_tarea": 1,
            "tareas_por_configuracion": 20,
            "muestras_por_configuracion": 20,
            "sesion": "una sola, motor vivo, las dos configuraciones seguidas (R3)",
            "percentil": "interpolacion lineal sobre la lista ordenada",
            "nota": (
                "R139 pide cinco repeticiones cuando la resolucion no alcanza. Aqui se publica la "
                "resolucion calculada: si la delta minima detectable es mayor que la diferencia "
                "medida, la diferencia no se afirma"
            ),
        },
        "por_configuracion": analisis,
        "P3": p3,
    }

    if opciones.json:
        print(json.dumps(salida, ensure_ascii=False, indent=1))
        return 0

    SALIDA.write_text(
        json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    for configuracion, bloque in analisis.items():
        lat = bloque["latencia"]
        print(
            f"\n{configuracion}:"
            f"\n  latencia p50   {lat['p50_ms']:.1f} ms  (p90 {lat['p90_ms']:.1f})"
            f"\n  rango          {lat['min_ms']:.1f} - {lat['max_ms']:.1f} ms "
            f"= {lat['rango_relativo_pct']:.2f} %"
            f"\n  D minima       {lat['delta_minima_detectable_ms']:.1f} ms"
            f"\n  tokens p50     {bloque['tokens']['p50']}"
            f"\n  ley            {bloque['ley'].get('pendiente_ms_por_token')} ms/token + "
            f"{bloque['ley'].get('ordenada_ms')} ms  (R2 {bloque['ley'].get('r2')})"
        )
    print(f"\ncociente sin/con = {cociente:.3f} ({lat_sin:.0f} ms frente a {lat_con:.0f} ms)")
    print(f"P3: {p3['veredicto']}")
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
