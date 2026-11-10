"""El tamano de la consulta lo decide una funcion: tabla por k, senal, ablacion y dos bancos.

Tickets T39 a T49 de la ronda 90.

# Cero generaciones nuevas (R124)

Todo sale de `examples/emergence-raw-v2.json`: **140 tareas x 6 celulas**, respuestas reales con su
confianza declarada y sus tokens. Lo que cambia entre politicas no es lo que el modelo respondio,
sino **a cuantas celulas se pregunta**. Eso es justo lo que mide esta fase.

# Reproducir antes de extender

La primera comprobacion del script no mide nada: recalcula el pool de seis celulas y exige que salga
**exactamente** lo que la ronda 89 publico —60 de seleccion, 53 de verificacion y 33 854 tokens—.
Si no cuadra, el script se para: una tabla por `k` construida sobre un comparador distinto del que
midio el pool no seria comparable con nada.

# Que es «resueltas»

Una tarea cuya respuesta compuesta pasa el comparador de la ronda 89, con la **verificacion cruzada**
como metodo (ADR 0167). Se publica con su resolucion: **1 tarea**. Una diferencia de una tarea esta
en el borde y no se afirma como mejora.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.agregacion import (  # noqa: E402
    consenso_numerico,
    seleccion,
    verificacion_cruzada,
)
from hecate.runtime.consulta_adaptativa import (  # noqa: E402
    MAXIMO_DE_CELULAS,
    UMBRAL_CONFIANZA,
    tamano_de_consulta,
)

if TYPE_CHECKING:
    from collections.abc import Callable

CRUDO: Final[Path] = RAIZ / "examples" / "emergence-raw-v2.json"
TAREAS: Final[Path] = RAIZ / "examples" / "judge-tasks.json"
MARGINAL: Final[Path] = RAIZ / "examples" / "pool-marginal-v89.json"
SALIDA: Final[Path] = RAIZ / "examples" / "consulta-adaptativa-v90.json"

#: El **tamano fijo** contra el que se compara la politica. No es la politica: es el liston que R140
#: exige nombrar para que la adaptatividad se pueda falsar. Antes de esta ronda `CONSULTADAS = 3`
#: decidia; ahora solo sirve de referencia.
CONSULTADAS: Final[int] = 3

#: El paso del barrido del umbral, que es su resolucion declarada (R126).
PASO: Final[int] = 100


def _acierta() -> Callable[[str, str], bool]:
    """Carga `acierta()` del medidor del pool, en vez de copiarlo.

    Dos definiciones de «acierta» son dos cifras para un concepto (R123), y esa es exactamente la
    forma en que un medidor empieza a mentir sin que nadie lo toque.
    """
    ruta = RAIZ / "scripts" / "measure-pool-v89.py"
    especificacion = importlib.util.spec_from_file_location("medidor_pool_v89", ruta)
    if especificacion is None or especificacion.loader is None:
        raise SystemExit(f"no se puede cargar {ruta}")
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    funcion: Callable[[str, str], bool] = modulo.acierta
    return funcion


def _cargar() -> tuple[dict, dict, list[str]]:
    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    orden = list(json.loads(MARGINAL.read_text(encoding="utf-8"))["ranking_por_aciertos_solos"])
    agrupadas: dict = {}
    for fila in crudo["filas"]:
        agrupadas.setdefault(str(fila["tarea"]), {})[str(fila["celda"])] = fila
    return agrupadas, tareas, orden


def _tokenizar(filas: list[dict]) -> int:
    return sum(int(str(f.get("tokens") or 0)) for f in filas)


def _medir(
    bolsa: list[str],
    agrupadas: dict,
    tareas: dict,
    celdas_de: Callable[[str], list[str]],
) -> dict:
    """Resueltas, tokens y composicion de una politica sobre una bolsa de tareas.

    `celdas_de(tarea)` devuelve **las celdas que esa politica consultaria**. La politica no ve la
    referencia en ningun momento: se le pasa la tarea, no la respuesta buena.
    """
    acierta = _acierta()
    resueltas = seleccion_ok = consenso_ok = componen = tokens = medidas = 0
    distribucion: dict[int, int] = {}
    for tarea in bolsa:
        celdas = [c for c in celdas_de(tarea) if c in agrupadas[tarea]]
        if not celdas:
            continue
        filas = [agrupadas[tarea][c] for c in celdas]
        referencia = str(tareas.get(tarea, {}).get("referencia") or "")
        medidas += 1
        tokens += _tokenizar(filas)
        distribucion[len(celdas)] = distribucion.get(len(celdas), 0) + 1
        if acierta(seleccion(filas).respuesta, referencia):
            seleccion_ok += 1
        if acierta(consenso_numerico(filas).respuesta, referencia):
            consenso_ok += 1
        resultado = verificacion_cruzada(filas)
        if acierta(resultado.respuesta, referencia):
            resueltas += 1
        if resultado.compone:
            componen += 1
    return {
        "tareas": medidas,
        "resueltas": resueltas,
        "seleccion": seleccion_ok,
        "consenso": consenso_ok,
        "componen": componen,
        "tokens": tokens,
        "tokens_por_resuelta": round(tokens / resueltas, 1) if resueltas else None,
        "distribucion_de_k": {str(k): v for k, v in sorted(distribucion.items())},
    }


def _repartir(agrupadas: dict) -> tuple[list[str], list[str], dict]:
    """Dos bancos disjuntos, por paridad del sha256 del identificador de la tarea.

    Se reparten **antes** de medir y se sellan: el sha256 de la lista ordenada se publica en el
    artefacto. Sin sello, «elegi el umbral en un banco y lo confirme en el otro» es una frase; con
    sello, el reparto se puede recalcular y comprobar que no se movio despues (R72).
    """
    identificadores = sorted(agrupadas)
    banco_b = [
        t for t in identificadores if int(hashlib.sha256(t.encode()).hexdigest(), 16) % 2 == 0
    ]
    conjunto_b = set(banco_b)
    banco_a = [t for t in identificadores if t not in conjunto_b]
    sellos = {
        "A": hashlib.sha256(json.dumps(banco_a, ensure_ascii=False).encode()).hexdigest(),
        "B": hashlib.sha256(json.dumps(banco_b, ensure_ascii=False).encode()).hexdigest(),
        "regla": "sha256(identificador) par -> banco B; impar -> banco A",
        "tareas_a": len(banco_a),
        "tareas_b": len(banco_b),
    }
    return banco_a, banco_b, sellos


def _confianza(agrupadas: dict, orden: list[str], tarea: str) -> float:
    """Lo unico que la politica puede mirar antes de decidir: lo que la primera celula declaro."""
    return float(str(agrupadas[tarea][orden[0]]["confianza"]))


def _barrido(agrupadas: dict, tareas: dict, orden: list[str], banco: list[str]) -> list[dict]:
    """Resueltas y tokens para cada umbral del barrido, con su paso declarado.

    La politica del barrido se escribe aqui y no en el runtime a proposito: el runtime recibe el
    umbral ya decidido. El barrido no es la politica, es la **resolucion** con la que se elige.
    """
    filas: list[dict] = []
    for paso in range(PASO // 2, PASO + 1):
        umbral = paso / PASO

        def politica(tarea: str, u: float = umbral) -> list[str]:
            segura = _confianza(agrupadas, orden, tarea) >= u
            return orden[:1] if segura else orden[:MAXIMO_DE_CELULAS]

        medida = _medir(banco, agrupadas, tareas, politica)
        filas.append(
            {
                "umbral": umbral,
                "resueltas": medida["resueltas"],
                "tokens": medida["tokens"],
            }
        )
    return filas


def _elegir_umbral(barrido_a: list[dict], barrido_b: list[dict]) -> dict:
    """El umbral es el punto que es maximo en los **dos** bancos a la vez.

    Si la interseccion esta vacia, el umbral no esta identificado y se dice, en vez de fabricar un
    intervalo que no existe.
    """
    tope_a = max(int(str(f["resueltas"])) for f in barrido_a)
    tope_b = max(int(str(f["resueltas"])) for f in barrido_b)
    maximos_a = [float(str(f["umbral"])) for f in barrido_a if int(str(f["resueltas"])) == tope_a]
    maximos_b = [float(str(f["umbral"])) for f in barrido_b if int(str(f["resueltas"])) == tope_b]
    comunes = sorted(set(maximos_a) & set(maximos_b))
    if not comunes:
        return {
            "umbral": UMBRAL_CONFIANZA,
            "identificado": False,
            "maximos_a": maximos_a,
            "maximos_b": maximos_b,
            "comunes": [],
            "lectura": (
                "los dos bancos no comparten ningun umbral maximo: el disparador no esta "
                "identificado con 140 tareas y el valor del modulo es una eleccion declarada"
            ),
        }
    return {
        "umbral": comunes[0],
        "identificado": True,
        "maximos_a": maximos_a,
        "maximos_b": maximos_b,
        "comunes": comunes,
        "lectura": (
            f"el unico umbral maximo en los dos bancos es {comunes[0]:.2f}"
            if len(comunes) == 1
            else f"{len(comunes)} umbrales maximos en los dos bancos; se toma el menor"
        ),
    }


def _ablacion(etiqueta: str, fijo: dict, adaptativa: dict) -> dict:
    """La ablacion de una politica contra un tamano fijo (R106, R140.4).

    Con las dos direcciones: lo que la adaptatividad **aporta** (tokens que se deja de gastar) y lo
    que **cuesta** (resueltas que se pierden). Un unico numero escondido en una de las dos es como se
    declara ganador a lo que empata.
    """
    delta_resueltas = int(str(adaptativa["resueltas"])) - int(str(fijo["resueltas"]))
    delta_tokens = int(str(adaptativa["tokens"])) - int(str(fijo["tokens"]))
    return {
        "contra": etiqueta,
        "resueltas_fijo": fijo["resueltas"],
        "resueltas_adaptativa": adaptativa["resueltas"],
        "delta_resueltas": delta_resueltas,
        "tokens_fijo": fijo["tokens"],
        "tokens_adaptativa": adaptativa["tokens"],
        "delta_tokens": delta_tokens,
        "delta_tokens_pct": round(100.0 * delta_tokens / max(int(str(fijo["tokens"])), 1), 1),
        "medible_en_resueltas": abs(delta_resueltas) >= 1,
    }


def _bloque_atribucion(seis: dict, fijo_k2: dict, adaptativa: dict) -> dict:
    return {
        "peldano_1_pool_completo_a_pool_de_dos": {
            "de_k": 6,
            "a_k": MAXIMO_DE_CELULAS,
            "delta_resueltas": int(str(fijo_k2["resueltas"])) - int(str(seis["resueltas"])),
            "delta_tokens": int(str(fijo_k2["tokens"])) - int(str(seis["tokens"])),
        },
        "peldano_2_pool_de_dos_a_adaptativa": {
            "de_k": MAXIMO_DE_CELULAS,
            "a": "funcion",
            "delta_resueltas": int(str(adaptativa["resueltas"])) - int(str(fijo_k2["resueltas"])),
            "delta_tokens": int(str(adaptativa["tokens"])) - int(str(fijo_k2["tokens"])),
        },
    }


def _bloque_bancos(contexto: dict, adaptativa_a: dict, adaptativa_b: dict) -> dict:
    agrupadas = contexto["agrupadas"]
    tareas = contexto["tareas"]
    orden = contexto["orden"]
    banco_a = contexto["banco_a"]
    banco_b = contexto["banco_b"]
    sellos = contexto["sellos"]
    bancos = {
        "sellos": sellos,
        "donde_se_eligio": "el umbral se elige en A y en B a la vez, por interseccion de maximos",
    }
    for clave, bolsa, adaptada in (
        ("A", banco_a, adaptativa_a),
        ("B", banco_b, adaptativa_b),
    ):
        fijo = _medir(bolsa, agrupadas, tareas, lambda _t: orden[:MAXIMO_DE_CELULAS])
        delta_resueltas = int(str(adaptada["resueltas"])) - int(str(fijo["resueltas"]))
        delta_tokens = int(str(adaptada["tokens"])) - int(str(fijo["tokens"]))
        bancos[clave] = {
            "tareas": len(bolsa),
            "resueltas_k2_fijo": fijo["resueltas"],
            "tokens_k2_fijo": fijo["tokens"],
            "resueltas_adaptativa": adaptada["resueltas"],
            "tokens_adaptativa": adaptada["tokens"],
            "delta_resueltas": delta_resueltas,
            "delta_tokens": delta_tokens,
            "delta_tokens_pct": round(100.0 * delta_tokens / max(int(str(fijo["tokens"])), 1), 1),
        }
    return bancos


def _bloque_p4(adaptativa: dict, fijo_k3: dict, blando: dict) -> dict:
    return {
        "prediccion": "la consulta adaptativa bate a k = 3 fijo en resueltas con <= tokens",
        "criterio_de_falsacion": "no bate -> R140 se falsa y el pool se queda",
        "resueltas_adaptativa": adaptativa["resueltas"],
        "resueltas_k3": fijo_k3["resueltas"],
        "tokens_adaptativa": adaptativa["tokens"],
        "tokens_k3": fijo_k3["tokens"],
        "se_cumple": (
            int(str(adaptativa["resueltas"])) > int(str(fijo_k3["resueltas"]))
            and int(str(adaptativa["tokens"])) <= int(str(fijo_k3["tokens"]))
        ),
        "lo_que_no_prueba": (
            "k = 2 fijo tambien bate a k = 3 fijo en las dos direcciones, asi que P4 la cumple "
            "cualquier politica que consulte dos celulas. Con ese liston P4 no distingue la "
            "adaptatividad de una constante mejor elegida. El liston que si la distingue es k = 2 "
            f"fijo: ahi el resultado es {blando['delta_resueltas']:+d} resueltas y "
            f"{blando['delta_tokens_pct']:+.1f} % de tokens."
        ),
    }


def _veredicto(blando: dict) -> tuple[str, str]:
    """O `efecto real`, o `fragil`, o `artefacto` (R75). No hay cuarto veredicto.

    El veredicto se emite contra **`k = 2` fijo**, no contra el liston de R140, y esto es el punto
    entero del ticket. `k = 3` fijo resuelve 57 tareas; cualquier politica que consulte dos gana por
    siete y el merito es del **tamano del pool**, no de la funcion. Contra `k = 2` fijo la unica
    diferencia posible es la adaptatividad, y ahi el resultado se parte en dos direcciones que no se
    pueden fundir en un solo numero:

    * **resueltas**: +1 tarea sobre 140, que es exactamente la resolucion declarada. No se afirma.
    * **tokens**: −7,3 %, muy por encima de la resolucion (1 token). Si se afirma.

    De ahi el veredicto compuesto: hay efecto real **en coste**, y no lo hay **en resueltas**. Llamar
    «efecto real» a secas venderia una mejora de calidad que no esta medida; llamar «artefacto» a
    todo Tiraria la parte de coste, que si esta medida.
    """
    resueltas = int(str(blando["delta_resueltas"]))
    tokens = int(str(blando["delta_tokens"]))
    if resueltas > 0 and tokens > 0:
        return "artefacto", "sube resueltas y sube tokens: se compro la mejora"
    if resueltas < 0 and tokens < 0:
        return "fragil", "baja tokens y baja resueltas: no hay direccion unica"
    if resueltas <= 0 and tokens >= 0:
        return (
            "artefacto",
            "revertir a tamano fijo no empeora en ninguna de las dos direcciones",
        )
    if resueltas == 0:
        return (
            "efecto real en coste, no en resueltas",
            (
                f"mismas resueltas y {blando['delta_tokens_pct']:+.1f} % de tokens: la funcion "
                "compra factura, no aciertos"
            ),
        )
    if abs(resueltas) <= 1:
        return (
            "efecto real en coste, no afirmable en resueltas",
            (
                f"{resueltas:+d} tarea es la resolucion declarada: en resueltas no se afirma nada; "
                f"en tokens, {blando['delta_tokens_pct']:+.1f} %"
            ),
        )
    return (
        "efecto real",
        f"{resueltas:+d} resueltas y {blando['delta_tokens_pct']:+.1f} %",
    )


def main() -> int:
    agrupadas, tareas, orden = _cargar()
    identificadores = sorted(agrupadas)
    banco_a, banco_b, sellos = _repartir(agrupadas)
    print("=== sellos de los dos bancos (antes de medir) ===")
    for clave in ("A", "B"):
        print(f"  {clave}: {sellos[clave][:16]}...  ({sellos['tareas_' + clave.lower()]} tareas)")

    seis = _medir(identificadores, agrupadas, tareas, lambda _t: orden)
    publicado = json.loads(MARGINAL.read_text(encoding="utf-8"))["pool_completo"]
    print("\n=== reproduccion del pool de seis (ronda 89) ===")
    for campo, obtenido in (
        ("seleccion", seis["seleccion"]),
        ("verificacion", seis["resueltas"]),
        ("tokens", seis["tokens"]),
    ):
        print(f"  {campo:12s} publicado={publicado[campo]:6d}  recalculado={obtenido:6d}")
        if int(str(obtenido)) != int(str(publicado[campo])):
            raise SystemExit(
                f"el comparador no reproduce `{campo}`: no se puede construir la tabla"
            )

    tabla = [
        {
            "k": k,
            **_medir(identificadores, agrupadas, tareas, lambda _t, k=k: orden[:k]),
        }
        for k in range(1, len(orden) + 1)
    ]
    print("\n=== tabla por k (140 tareas) ===")
    print(f"{'k':>2} {'resueltas':>10} {'tokens':>8} {'tok/resuelta':>13} {'componen':>9}")
    for fila in tabla:
        print(
            f"{fila['k']:>2} {fila['resueltas']:>10} {fila['tokens']:>8} "
            f"{fila['tokens_por_resuelta']:>13} {fila['componen']:>9}"
        )

    barrido_a = _barrido(agrupadas, tareas, orden, banco_a)
    barrido_b = _barrido(agrupadas, tareas, orden, banco_b)
    barrido_t = _barrido(agrupadas, tareas, orden, identificadores)
    eleccion = _elegir_umbral(barrido_a, barrido_b)
    umbral = float(str(eleccion["umbral"]))
    print(f"\n=== senal: confianza de la primera celula, umbral {umbral:.2f} ===")
    print(f"  maximos en A: {eleccion['maximos_a']}")
    print(f"  maximos en B: {eleccion['maximos_b']}")
    print(f"  comunes:      {eleccion['comunes']}  -> {eleccion['lectura']}")
    if abs(umbral - UMBRAL_CONFIANZA) > 1e-9:
        print(f"  AVISO: el modulo declara {UMBRAL_CONFIANZA:.2f} y el barrido elige {umbral:.2f}")

    def politica(tarea: str) -> list[str]:
        confianza = _confianza(agrupadas, orden, tarea)
        return orden[: tamano_de_consulta([confianza if confianza >= umbral else 0.0])]

    adaptativa = _medir(identificadores, agrupadas, tareas, politica)
    adaptativa_a = _medir(banco_a, agrupadas, tareas, politica)
    adaptativa_b = _medir(banco_b, agrupadas, tareas, politica)
    print("\n=== politica adaptativa ===")
    print(
        f"  total   resueltas={adaptativa['resueltas']:3d} tokens={adaptativa['tokens']:6d} "
        f"k={adaptativa['distribucion_de_k']}"
    )
    print(f"  banco A resueltas={adaptativa_a['resueltas']:3d} tokens={adaptativa_a['tokens']:6d}")
    print(f"  banco B resueltas={adaptativa_b['resueltas']:3d} tokens={adaptativa_b['tokens']:6d}")

    fijo_k3 = next(f for f in tabla if f["k"] == CONSULTADAS)
    fijo_k2 = next(f for f in tabla if f["k"] == MAXIMO_DE_CELULAS)
    duro = _ablacion(f"k = {CONSULTADAS} fijo (el liston de R140)", fijo_k3, adaptativa)
    blando = _ablacion(
        f"k = {MAXIMO_DE_CELULAS} fijo (el techo de la funcion)", fijo_k2, adaptativa
    )
    veredicto, motivo = _veredicto(blando)
    ablacion = {
        "que_se_revierte": (
            "la funcion `tamano_de_consulta` sustituida por un tamano fijo, con el mismo orden de "
            "consulta y el mismo metodo de composicion"
        ),
        "contra_k3_fijo": duro,
        "contra_k2_fijo": blando,
        "veredicto": veredicto,
        "veredicto_contra": f"k = {MAXIMO_DE_CELULAS} fijo",
        "motivo_del_veredicto": motivo,
        "lectura": (
            f"contra k = {CONSULTADAS} fijo la politica resuelve {duro['delta_resueltas']:+d} tareas "
            f"y gasta {duro['delta_tokens_pct']:+.1f} % de tokens. Contra k = {MAXIMO_DE_CELULAS} "
            f"fijo, que es el liston que de verdad manda, resuelve {blando['delta_resueltas']:+d} y "
            f"gasta {blando['delta_tokens_pct']:+.1f} %. La diferencia entre los dos listones es el "
            "tamano del pool, no la adaptatividad: quien atribuya todo el merito a la funcion se "
            "queda con el merito del pool."
        ),
    }

    bancos = _bloque_bancos(
        {
            "agrupadas": agrupadas,
            "tareas": tareas,
            "orden": orden,
            "banco_a": banco_a,
            "banco_b": banco_b,
            "sellos": sellos,
        },
        adaptativa_a,
        adaptativa_b,
    )
    print("\n=== los dos bancos, contra k = 2 fijo ===")
    for clave in ("A", "B"):
        b = bancos[clave]
        print(
            f"  {clave}: resueltas {b['resueltas_k2_fijo']} -> {b['resueltas_adaptativa']} "
            f"({b['delta_resueltas']:+d})  tokens {b['tokens_k2_fijo']} -> "
            f"{b['tokens_adaptativa']} ({b['delta_tokens_pct']:+.1f} %)"
        )

    artefacto = {
        "generado_por": "scripts/measure-consulta-adaptativa-v90.py",
        "regla": "R140 · el tamano de la consulta lo decide una funcion, no una constante",
        "fuente": "examples/emergence-raw-v2.json (140 tareas x 6 celulas)",
        "generaciones_nuevas": 0,
        "orden_de_consulta": orden,
        "metodo_de_composicion": "verificacion_cruzada (ADR 0167), el mismo de la ronda 89",
        "unidad": {
            "resueltas": "tareas cuya respuesta compuesta pasa el comparador de la ronda 89",
            "tokens": "tokens generados por las celdas consultadas, no los entregados",
        },
        "resolucion": {
            "resueltas": "1 tarea",
            "tokens": "1 token (recuento exacto)",
            "umbral": f"{1.0 / PASO:.2f}",
        },
        "tabla_por_k": tabla,
        "senal": {
            "nombre": "confianza declarada por la primera celula",
            "modulo": "python/hecate/runtime/consulta_adaptativa.py",
            "umbral": umbral,
            "elegido_por": "interseccion de los umbrales maximos de los dos bancos",
            "identificado": eleccion["identificado"],
            "barrido_a": barrido_a,
            "barrido_b": barrido_b,
            "barrido_total": barrido_t,
            "descartada": (
                "el acuerdo entre las dos primeras celulas: se ponen de acuerdo en 8 de 140, asi "
                "que la senal vale «discrepan» en el 94 % y no reparte nada"
            ),
        },
        "politica_adaptativa": adaptativa,
        "ablacion": ablacion,
        "atribucion": _bloque_atribucion(seis, fijo_k2, adaptativa),
        "bancos": bancos,
        "contraste_p4": _bloque_p4(adaptativa, fijo_k3, blando),
        "fijo_de_referencia": CONSULTADAS,
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\nescrito {SALIDA}")
    print(f"ablacion: {ablacion['veredicto']}")
    print(f"P4 se cumple: {artefacto['contraste_p4']['se_cumple']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
