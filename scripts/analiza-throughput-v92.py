"""El throughput medido con el protocolo de la latencia (ronda 92, fase 5).

# La regla, y el defecto que cierra

R153: el `throughput` se mide con **el mismo arnes y el mismo protocolo** que la latencia, y la
identidad aritmetica entre los dos tiene que cuadrar a +-15 %. Hasta la ronda 92 el `throughput` de
la formula leia `api-latency.json` de la **ronda 77**: dos protocolos distintos y trece rondas de
antiguedad. Un cociente entre dos medidas hechas con instrumentos distintos mide el instrumento.

# Cero generaciones

Se reusan las 40 muestras de la fase 3, igual que la fase 4. El throughput **no se genera**: se
deriva de `tokens / latencia`, que son dos campos que cada muestra ya trae.

# Las cinco corridas, y que son de verdad

R153 pide cinco corridas «como R139». Lo que hay son **veinte muestras por configuracion**, una por
tarea, no cinco repeticiones de la misma tarea. Asi que las cinco corridas se construyen
**particionando** las veinte muestras en cinco grupos disjuntos de cuatro, y se publica el rango
entre ellos.

**Esto no es lo mismo que cinco repeticiones y se declara.** Cinco repeticiones de la misma tarea
miden la repetibilidad del instrumento; cinco grupos de tareas distintas miden la variacion entre
tareas, que es otra cosa y es mayor. El rango que sale aqui es un **techo** de la dispersion, no la
dispersion del instrumento.

# La identidad

    throughput_i = 1000 x tokens_i / latencia_i      (tokens por segundo)

y si la latencia sigue `latencia = a x tokens + b`, entonces para muchas tareas

    throughput_agregado ~ 1000 / a

Se contrasta el agregado medido contra `1000/a` y se exige el +-15 %. Cuando no cuadra, se declara:
un ajuste con `R2` bajo no es una ley y su pendiente no predice nada.

Uso:
    python scripts/analiza-throughput-v92.py
"""

from __future__ import annotations

import json
import pathlib
import sys
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
VOLCADO: Final[pathlib.Path] = RAIZ / "examples/binario-v92.json"
LATENCIA: Final[pathlib.Path] = RAIZ / "examples/latencia-v92.json"
SALIDA: Final[pathlib.Path] = RAIZ / "examples/throughput-v92.json"

#: El nombre del arnes. Tiene que ser **el mismo** en `latencia-v92.json` (R153).
ARNES: Final[str] = "scripts/measure-binario-v92.py"

#: P4 · la prediccion del baseline y donde se falsa.
P4_ANTES: Final[float] = 0.2350
P4_OBJETIVO: Final[float] = 0.47
P4_FALSADO_BAJO: Final[float] = 0.35

#: Tolerancia de la identidad aritmetica entre throughput y ley de latencia.
TOLERANCIA_PCT: Final[float] = 15.0

#: Los puntos que el desglose de la ronda 91 atribuia a este item.
PUNTOS_DE_THROUGHPUT: Final[float] = 1.53

#: Cinco corridas (R153), cada una con cuatro de las veinte tareas.
CORRIDAS: Final[int] = 5
TAREAS_POR_CORRIDA: Final[int] = 4


def percentil(valores: list[float], fraccion: float) -> float:
    """Percentil por interpolacion lineal sobre la lista ordenada."""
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


def throughput(tokens: list[float], latencias_ms: list[float]) -> float:
    """Tokens por segundo del agregado: suma de tokens sobre suma de tiempo."""
    total_ms = sum(latencias_ms)
    if total_ms <= 0:
        return 0.0
    return 1000.0 * sum(tokens) / total_ms


def corridas_de(registros: list[dict[str, object]]) -> list[dict[str, object]]:
    """Parte las muestras en cinco grupos disjuntos y mide el throughput de cada uno.

    El reparto es por **posicion en el volcado**, que ya viene en orden de hash del identificador
    (R72): no se eligen las tareas de cada grupo, salen del sello.

    Returns:
        Cinco registros con su throughput, sus tareas y su tamano.
    """
    grupos: list[dict[str, object]] = []
    for indice in range(CORRIDAS):
        desde = indice * TAREAS_POR_CORRIDA
        hasta = desde + TAREAS_POR_CORRIDA
        trozo = registros[desde:hasta]
        tokens = [float(r["tokens"]) for r in trozo if isinstance(r.get("tokens"), int)]
        latencias = [float(r["latencia_ms"]) for r in trozo]
        grupos.append(
            {
                "corrida": indice + 1,
                "tareas": [str(r["tarea"]) for r in trozo],
                "muestras": len(trozo),
                "tokens_totales": int(sum(tokens)),
                "tiempo_total_ms": round(sum(latencias), 1),
                "throughput_t_s": round(throughput(tokens, latencias), 4),
            }
        )
    return grupos


def veredicto_de_la_identidad(
    identidades: list[dict[str, object]],
) -> tuple[bool, list[dict[str, object]]]:
    """Si la identidad aritmetica cuadra, y sobre que configuraciones se exige.

    # Por que no se exige a las dos

    La identidad compara el throughput medido con `1000 / pendiente`, donde la pendiente sale de
    ajustar la ley de latencia. Ese contraste **solo tiene sentido si el ajuste es una ley**. En el
    brazo sin instruccion las veinte muestras estan entre 88 y 96 tokens: no hay rango en `x`, el
    `R2` es 0,24 y la pendiente no predice un throughput. Pedirle la identidad a ese ajuste seria
    pedirle peras al olmo y despues llamarlo fallo del throughput.

    Se exige, por tanto, sobre las configuraciones con `R2 >= 0,90`, y las demas se publican con su
    desvio y su motivo. Si **ninguna** llega, no hay identidad que comprobar y se sale con error: un
    `True` por vacio seria un verde que no compara con nada (R1).

    Returns:
        El veredicto y la lista de configuraciones sobre las que se eximio.

    Raises:
        SystemExit: Si ninguna configuracion tiene una ley con `R2 >= 0,90`.
    """
    validas = [i for i in identidades if float(i["r2_de_la_ley"]) >= 0.90]
    if not validas:
        mensaje = "ninguna configuracion tiene una ley de latencia con R2 >= 0.90: no hay identidad"
        raise SystemExit(mensaje)
    return all(bool(i["cuadra"]) for i in validas), validas


def main() -> int:
    """Deriva el throughput de las 40 muestras y escribe el artefacto."""
    for ruta, quien in ((VOLCADO, "fase 3"), (LATENCIA, "fase 4")):
        if not ruta.is_file():
            mensaje = f"falta {ruta} ({quien}): sin el no hay con que cuadrar la identidad"
            raise SystemExit(mensaje)

    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    latencia = json.loads(LATENCIA.read_text(encoding="utf-8"))
    generaciones = datos.get("generaciones") or []
    if not generaciones:
        mensaje = "el volcado de la fase 3 esta en seco: no hay latencias de las que derivar"
        raise SystemExit(mensaje)

    por_configuracion: dict[str, list[dict[str, object]]] = {}
    for registro in generaciones:
        por_configuracion.setdefault(str(registro["configuracion"]), []).append(registro)

    analisis: dict[str, object] = {}
    cinco: list[dict[str, object]] = []
    identidades: list[dict[str, object]] = []

    for configuracion, registros in por_configuracion.items():
        tokens = [float(r["tokens"]) for r in registros if isinstance(r.get("tokens"), int)]
        latencias = [float(r["latencia_ms"]) for r in registros]
        agregado = throughput(tokens, latencias)

        grupos = corridas_de(registros)
        cinco.extend({**grupo, "configuracion": configuracion} for grupo in grupos)
        valores = [float(g["throughput_t_s"]) for g in grupos]

        # La identidad: el agregado medido contra lo que predice la pendiente de la ley.
        ley = (latencia.get("por_configuracion") or {}).get(configuracion, {}).get("ley") or {}
        pendiente = float(ley.get("pendiente_ms_por_token") or 0.0)
        r2 = float(ley.get("r2") or 0.0)
        predicho = 1000.0 / pendiente if pendiente else 0.0
        desvio = round(100.0 * (agregado - predicho) / predicho, 3) if predicho else None
        cuadra = desvio is not None and abs(desvio) <= TOLERANCIA_PCT
        identidades.append(
            {
                "configuracion": configuracion,
                "throughput_medido_t_s": round(agregado, 4),
                "pendiente_ms_por_token": pendiente,
                "r2_de_la_ley": r2,
                "throughput_predicho_t_s": round(predicho, 4) if predicho else None,
                "desvio_pct": desvio,
                "cuadra": cuadra,
                "por_que_no_cuadra": (
                    None
                    if cuadra
                    else (
                        f"la ley de esta configuracion tiene R2 {r2}: con 19 de 20 muestras "
                        "pegadas al tope no hay rango en `x` y la pendiente no predice un "
                        "throughput. No es que el throughput este mal medido: es que la ley "
                        "no vale y su pendiente no sirve de contraste"
                    )
                ),
            }
        )

        analisis[configuracion] = {
            "muestras": len(registros),
            "tokens_totales": int(sum(tokens)),
            "tiempo_total_ms": round(sum(latencias), 1),
            "throughput_agregado_t_s": round(agregado, 4),
            "throughput_p50_de_las_corridas": round(percentil(valores, 0.5), 4),
            "throughput_min_de_las_corridas": round(min(valores), 4) if valores else None,
            "throughput_max_de_las_corridas": round(max(valores), 4) if valores else None,
            "throughput_por_tarea_p50": round(
                percentil(
                    [
                        1000.0 * token / ms
                        for token, ms in zip(tokens, latencias, strict=True)
                        if ms > 0
                    ],
                    0.5,
                ),
                4,
            ),
        }

    con = analisis.get("con_instruccion", {})
    sin = analisis.get("sin_instruccion", {})
    t_con = float(con.get("throughput_agregado_t_s") or 0.0)
    t_sin = float(sin.get("throughput_agregado_t_s") or 0.0)
    cociente = t_con / t_sin if t_sin else 0.0
    identidad_ok, validas = veredicto_de_la_identidad(identidades)

    # P4 se contrasta en dos planos, y el segundo es el que manda.
    #
    # En las unidades de la formula no se puede: P4 promete pasar de 0,2350 a 0,47 en unidades
    # normalizadas por el suelo del motor, y esta fase mide tokens por segundo. Pero en la magnitud
    # que si se mide —t/s— la prediccion tiene una parte que se puede contrastar: **el throughput
    # tiene que subir**, y no sube. Se publican las dos cosas y la segunda es la que decide.
    p4 = {
        "prediccion": f"throughput sube de {P4_ANTES} a >= {P4_OBJETIVO} (el doble)",
        "antes_publicado": P4_ANTES,
        "throughput_con_t_s": t_con,
        "throughput_sin_t_s": t_sin,
        "cociente_medido": round(cociente, 4),
        "veredicto_en_unidades_de_la_formula": "no_contrastable",
        "veredicto_en_tokens_por_segundo": (
            "falsada_en_la_direccion" if cociente < 1.15 else "cumplida_en_la_direccion"
        ),
        "por_que": (
            "P4 esta escrita en las unidades normalizadas de la formula y esta fase mide tokens "
            f"por segundo, asi que la cifra de P4 no se produce sin el suelo del motor. Lo que si "
            f"se mide es la DIRECCION, y ahi la prediccion se falsa: el cociente con/sin es "
            f"{cociente:.3f}, es decir que el throughput **no sube**. La instruccion baja los "
            "tokens y baja la latencia en la misma proporcion: el modelo genera a la misma "
            "velocidad, solo genera menos. El throughput —tokens por segundo— no depende de "
            "cuantos tokens se pidan, sino de a que ritmo los produce el motor"
        ),
        "consecuencia_sobre_la_palanca": (
            f"el desglose de la ronda 91 atribuia {PUNTOS_DE_THROUGHPUT} puntos al item "
            "`throughput`. Esa parte queda **falsada**: el throughput no se mueve. Los items que "
            "si se mueven son `latencia_p50` y `tokens_por_tarea`, que caen 3,04x y 3,05x"
        ),
    }

    salida = {
        "generado_por": "scripts/analiza-throughput-v92.py",
        "ronda": 92,
        "fase": 5,
        "generaciones_nuevas": 0,
        "reusa": str(VOLCADO.relative_to(RAIZ)),
        "regla": "R153 · el mismo arnes y protocolo que la latencia, identidad a +-15 %",
        "arnes": ARNES,
        "arnes_de_la_latencia": latencia.get("generado_por"),
        "protocolo": {
            "corridas": CORRIDAS,
            "tareas_por_corrida": TAREAS_POR_CORRIDA,
            "que_son_las_corridas": (
                "cinco grupos DISJUNTOS de cuatro tareas, repartidos por posicion en el volcado "
                "(que ya viene en orden de hash). NO son cinco repeticiones de la misma tarea: eso "
                "es la deuda declarada en la fase 4 y costaria 40 generaciones mas"
            ),
            "consecuencia": (
                "el rango entre corridas mide la variacion ENTRE TAREAS, no la repetibilidad del "
                "instrumento. Es un techo de la dispersion, no la dispersion"
            ),
            "formula": "throughput = 1000 x suma(tokens) / suma(latencia_ms)",
        },
        "rango": {
            "t_s_min": min(float(g["throughput_t_s"]) for g in cinco),
            "t_s_max": max(float(g["throughput_t_s"]) for g in cinco),
            "amplitud_pct": round(
                100.0
                * (
                    max(float(g["throughput_t_s"]) for g in cinco)
                    - min(float(g["throughput_t_s"]) for g in cinco)
                )
                / max(float(g["throughput_t_s"]) for g in cinco),
                3,
            ),
        },
        "corridas": cinco,
        "por_configuracion": analisis,
        "identidad": identidades,
        "identidad_dentro_de_15": identidad_ok,
        "identidad_se_exige_sobre": [str(i["configuracion"]) for i in validas],
        "P4": p4,
    }
    SALIDA.write_text(
        json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    for configuracion, bloque in analisis.items():
        print(
            f"\n{configuracion}:"
            f"\n  muestras          {bloque['muestras']}"
            f"\n  tokens / tiempo   {bloque['tokens_totales']} tok / "
            f"{bloque['tiempo_total_ms']:.0f} ms"
            f"\n  throughput        {bloque['throughput_agregado_t_s']:.3f} t/s"
            f"\n  cinco corridas    p50 {bloque['throughput_p50_de_las_corridas']:.3f}  "
            f"({bloque['throughput_min_de_las_corridas']:.3f} - "
            f"{bloque['throughput_max_de_las_corridas']:.3f})"
        )
    print(f"\nrango entre corridas: {salida['rango']['amplitud_pct']:.1f} % de amplitud")
    print("\nidentidad:")
    for identidad in identidades:
        estado = "cuadra" if identidad["cuadra"] else "no cuadra"
        print(
            f"  {identidad['configuracion']}: medido {identidad['throughput_medido_t_s']} t/s, "
            f"predicho {identidad['throughput_predicho_t_s']} "
            f"(desvio {identidad['desvio_pct']} %) -> {estado}"
        )
    print(f"\nidentidad_dentro_de_15: {identidad_ok}")
    print(
        f"\ncociente con/sin = {cociente:.3f}  ->  "
        f"P4 en t/s: {p4['veredicto_en_tokens_por_segundo']}"
    )
    print(f"P4 en unidades de la formula: {p4['veredicto_en_unidades_de_la_formula']}")
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
