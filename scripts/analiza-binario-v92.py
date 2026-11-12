"""Contrasta P1 y P2 contra las 40 generaciones del binario (ronda 92, fase 3).

# Que decide

* **P1** — el binario con la instruccion baja de **62,12 a <= 20** tokens por tarea.
  Se falsa si sale **> 30**: querria decir que la instruccion no gobierna el motor y la palanca
  no existe.
* **P2** — el cumplimiento del formato en el binario es **>= 85 %**.
  Se falsa si sale **< 70 %**: el motor ignora la instruccion y R149 no se puede cumplir.

Las dos se leen del **mismo volcado** y de la **misma sesion**. Contrastarlas con numeros de rondas
anteriores seria comparar dos sistemas y dos maquinas, que es lo que R14 prohibe.

# Que es «cumplir el formato»

El texto de sistema pide una respuesta **breve y directa**. Una respuesta que cumple:

1. no esta vacia;
2. tiene **<= 12 palabras** (breve);
3. no repite la ultima frase del enunciado ni el mensaje de sistema (directa: contesta, no
   continua). Se detecta por la **tasa de repeticion**: el numero de veces que aparece la frase mas
   larga repetida del texto.

El tercer criterio es el que separa «contesto» de «siguio escribiendo». El brazo A de la fase 1
llenaba 96 tokens repitiendo `' Por ejemplo, 10:00, 12:30, etc.'`; una regla que solo mirara la
longitud daria por bueno un bucle corto.

Uso:
    python scripts/analiza-binario-v92.py
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
from collections import Counter
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
VOLCADO: Final[pathlib.Path] = RAIZ / "examples/binario-v92.json"
SALIDA: Final[pathlib.Path] = RAIZ / "examples/binario-analisis-v92.json"

#: El banco canonico del juez: 140 tareas con `referencia` y `keywords`. Es el que usa el juez de
#: verdad; leer los `keywords` de otro sitio los deja vacios y la correccion sale al reves.
BANCO_JUEZ: Final[pathlib.Path] = RAIZ / "examples/judge-tasks.json"

sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

#: P1: lo que se predijo y donde se falsa.
P1_OBJETIVO: Final[float] = 20.0
P1_FALSADO_DESDE: Final[float] = 30.0
P1_ANTES: Final[float] = 62.12

#: P2: lo que se predijo y donde se falsa.
P2_OBJETIVO: Final[float] = 85.0
P2_FALSADO_DESDE: Final[float] = 70.0

#: Una respuesta «breve» segun el texto de sistema.
MAX_PALABRAS: Final[int] = 12

#: Cuantas veces puede repetirse la frase mas repetida antes de llamarlo bucle.
MAX_REPETICIONES: Final[int] = 2


def frases(texto: str) -> list[str]:
    """Trocea el texto en frases de al menos tres palabras."""
    trozos = re.split(r"(?<=[.?!;:])\s+|\n+", texto)
    return [t.strip() for t in trozos if len(t.split()) >= 3]


def repeticion(texto: str) -> tuple[str, int]:
    """Devuelve la frase mas repetida y cuantas veces aparece.

    Un bucle se reconoce por esto y no por la longitud: el brazo A de la fase 1 gastaba 96 tokens
    repitiendo la misma frase, y un bucle corto tambien es un bucle.
    """
    cuenta = Counter(frases(texto))
    if not cuenta:
        return "", 1
    frase, veces = cuenta.most_common(1)[0]
    return frase, veces


def cumple(registro: dict[str, object]) -> tuple[bool, list[str]]:
    """Si la respuesta cumple el formato pedido, y por que no cuando no.

    Returns:
        El veredicto y la lista de motivos por los que no cumple (vacia si cumple).
    """
    texto = str(registro.get("texto") or "").strip()
    motivos: list[str] = []
    if not texto:
        return False, ["vacia"]

    palabras = len(texto.split())
    if palabras > MAX_PALABRAS:
        motivos.append(f"{palabras} palabras > {MAX_PALABRAS}")

    frase, veces = repeticion(texto)
    if veces > MAX_REPETICIONES:
        motivos.append(f"repite «{frase[:32]}» x{veces}")

    # Continuar el enunciado no es contestar: si el texto empieza por el enunciado, es el mismo
    # texto otra vez.
    enunciado = str(registro.get("enunciado") or "").strip()
    if enunciado and texto.startswith(enunciado[:24]):
        motivos.append("repite el enunciado")

    return not motivos, motivos


def media(valores: list[float]) -> float:
    """Media aritmetica; cero si la lista esta vacia."""
    return sum(valores) / len(valores) if valores else 0.0


def mediana(valores: list[float]) -> float:
    """Mediana; cero si la lista esta vacia.

    Se publica **al lado** de la media y no en su lugar. La media de tokens esta dominada por las
    tareas que llegan al tope, y con cuatro de veinte pegadas al tope la media dice mas del tope que
    del comportamiento tipico. La mediana dice lo tipico, pero **no sustituye** al umbral de P1: el
    62,12 que P1 prometia bajar era una media, y una prediccion sobre una media se contrasta con una
    media. Cambiar de estadistico despues de ver el numero es elegir el denominador despues del
    numerador, que es el defecto que este repositorio tiene anotado dos veces.
    """
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    medio = len(ordenados) // 2
    if len(ordenados) % 2 == 1:
        return ordenados[medio]
    return (ordenados[medio - 1] + ordenados[medio]) / 2.0


def nota_de_la_configuracion(
    registros: list[dict[str, object]], tareas: dict[str, dict[str, object]]
) -> dict[str, object]:
    """La nota del juez de tres componentes para una configuracion (T33).

    Se anadio despues de cerrar la fase 3, y se dice: el ticket T33 pedia la nota de las dos
    configuraciones con el juez vigente (R138) y la fase 3 lo cerro contra un volcado que no la
    tenia. Se calcula aqui, sobre las mismas 40 respuestas, con **cero generaciones nuevas**: el
    volcado guarda el texto y el banco canonico guarda la referencia y los `keywords`.

    Returns:
        La nota media, sus dos componentes y el numero de respuestas correctas.
    """
    juez = TaskJudge()
    notas: list[float] = []
    correcciones: list[float] = []
    razonamientos: list[float] = []
    for registro in registros:
        tarea = tareas.get(str(registro["tarea"]))
        if tarea is None:
            continue
        veredicto = juez.puntuar_una(
            tarea=str(registro["tarea"]),
            respuesta=str(registro["texto"]),
            referencia=str(tarea["referencia"]),
            keywords=list(tarea["keywords"]),  # type: ignore[call-overload]
        )
        notas.append(veredicto.nota)
        correcciones.append(veredicto.correccion)
        razonamientos.append(veredicto.razonamiento)
    return {
        "juez": "TaskJudge de tres componentes (el vigente, R138)",
        "banco": str(BANCO_JUEZ.relative_to(RAIZ)),
        "n": len(notas),
        "nota": round(media(notas), 4),
        "correccion": round(media(correcciones), 4),
        "razonamiento": round(media(razonamientos), 4),
        "correctas": sum(1 for n in notas if n >= juez.umbral),
        "umbral_de_correcta": juez.umbral,
        "generaciones_nuevas": 0,
    }


def main() -> int:
    """Contrasta P1 y P2 y escribe el analisis."""
    if not VOLCADO.is_file():
        mensaje = f"no esta el volcado: {VOLCADO} (scripts/measure-binario-v92.py)"
        raise SystemExit(mensaje)
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    generaciones = datos.get("generaciones") or []
    if not generaciones:
        mensaje = "el volcado no tiene generaciones: se escribio en seco"
        raise SystemExit(mensaje)

    por_configuracion: dict[str, list[dict[str, object]]] = {}
    for registro in generaciones:
        por_configuracion.setdefault(str(registro["configuracion"]), []).append(registro)

    tareas = {str(t["id"]): t for t in json.loads(BANCO_JUEZ.read_text(encoding="utf-8"))["tareas"]}

    resumen: dict[str, object] = {}
    for configuracion, registros in por_configuracion.items():
        tokens = [float(r["tokens"]) for r in registros if isinstance(r.get("tokens"), int)]
        latencias = [float(r["latencia_ms"]) for r in registros]
        veredictos = [cumple(r) for r in registros]
        cumplen = sum(1 for ok, _ in veredictos if ok)
        resumen[configuracion] = {
            "tareas": len(registros),
            "tokens_media": round(media(tokens), 4),
            "tokens_mediana": round(mediana(tokens), 4),
            "tokens_min": min(tokens) if tokens else None,
            "tokens_max": max(tokens) if tokens else None,
            "tareas_bajo_20_tokens": sum(1 for t in tokens if t <= 20.0),
            "tareas_en_el_tope": sum(1 for t in tokens if t >= 90.0),
            "latencia_ms_media": round(media(latencias), 3),
            "palabras_media": round(media([float(r["palabras"]) for r in registros]), 3),
            "cumplen": cumplen,
            "cumplimiento_pct": round(100.0 * cumplen / len(registros), 2),
            "nota_del_juez": nota_de_la_configuracion(registros, tareas),
            "motivos": {
                str(r["tarea"]): motivos
                for r, (ok, motivos) in zip(registros, veredictos, strict=True)
                if not ok
            },
        }

    con = resumen.get("con_instruccion", {})
    sin = resumen.get("sin_instruccion", {})

    # P1
    tokens_con = float(con.get("tokens_media") or 0.0)
    p1 = {
        "prediccion": f"tokens/tarea baja de {P1_ANTES} a <= {P1_OBJETIVO}",
        "antes_publicado": P1_ANTES,
        "medido_con_instruccion": round(tokens_con, 4),
        "medido_sin_instruccion": round(float(sin.get("tokens_media") or 0.0), 4),
        "veredicto": (
            "cumplida"
            if tokens_con <= P1_OBJETIVO
            else ("falsada" if tokens_con > P1_FALSADO_DESDE else "indeterminada")
        ),
        "por_que": (
            f"el umbral de falsacion es > {P1_FALSADO_DESDE}: por encima de ahi la instruccion no "
            "gobierna el motor y la palanca no existe"
        ),
    }

    # P2
    cumplimiento_con = float(con.get("cumplimiento_pct") or 0.0)
    p2 = {
        "prediccion": f"cumplimiento del formato >= {P2_OBJETIVO} %",
        "medido_con_instruccion_pct": cumplimiento_con,
        "medido_sin_instruccion_pct": float(sin.get("cumplimiento_pct") or 0.0),
        "veredicto": (
            "cumplida"
            if cumplimiento_con >= P2_OBJETIVO
            else ("falsada" if cumplimiento_con < P2_FALSADO_DESDE else "indeterminada")
        ),
        "por_que": (
            f"el umbral de falsacion es < {P2_FALSADO_DESDE} %: por debajo el motor ignora la "
            "instruccion y R149 no se puede cumplir"
        ),
    }

    analisis = {
        "generado_por": "scripts/analiza-binario-v92.py",
        "ronda": 92,
        "fase": 3,
        "volcado": str(VOLCADO.relative_to(RAIZ)),
        "generaciones": len(generaciones),
        "por_configuracion": resumen,
        "P1": p1,
        "P2": p2,
        "criterio_de_cumplimiento": {
            "no_vacia": True,
            "max_palabras": MAX_PALABRAS,
            "max_repeticiones_de_una_frase": MAX_REPETICIONES,
            "no_repite_el_enunciado": True,
        },
    }
    SALIDA.write_text(
        json.dumps(analisis, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"generaciones: {len(generaciones)}")
    for configuracion, resumen_cfg in resumen.items():
        print(
            f"\n{configuracion}:"
            f"\n  tareas          {resumen_cfg['tareas']}"
            f"\n  tokens media    {resumen_cfg['tokens_media']}  "
            f"(min {resumen_cfg['tokens_min']} max {resumen_cfg['tokens_max']})"
            f"\n  tokens mediana  {resumen_cfg['tokens_mediana']}  "
            f"(descriptiva, NO sustituye al umbral)"
            f"\n  bajo 20 tokens  {resumen_cfg['tareas_bajo_20_tokens']}/"
            f"{resumen_cfg['tareas']}   en el tope: {resumen_cfg['tareas_en_el_tope']}"
            f"\n  latencia media  {resumen_cfg['latencia_ms_media']} ms"
            f"\n  palabras media  {resumen_cfg['palabras_media']}"
            f"\n  cumplen         {resumen_cfg['cumplen']}/{resumen_cfg['tareas']} "
            f"= {resumen_cfg['cumplimiento_pct']} %"
            f"\n  nota del juez   {resumen_cfg['nota_del_juez']['nota']} "
            f"(corr {resumen_cfg['nota_del_juez']['correccion']}, "
            f"raz {resumen_cfg['nota_del_juez']['razonamiento']})"
        )
        if resumen_cfg["motivos"]:
            print("  no cumplen:")
            for tarea, motivos in list(resumen_cfg["motivos"].items())[:8]:
                print(f"    {tarea}: {'; '.join(motivos)}")

    print(f"\nP1 · {p1['veredicto'].upper()} — {p1['prediccion']}")
    print(
        f"     medido {p1['medido_con_instruccion']} (con) "
        f"frente a {p1['medido_sin_instruccion']} (sin)"
    )
    print(f"P2 · {p2['veredicto'].upper()} — {p2['prediccion']}")
    print(
        f"     medido {p2['medido_con_instruccion_pct']} % (con) frente a "
        f"{p2['medido_sin_instruccion_pct']} % (sin)"
    )
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
