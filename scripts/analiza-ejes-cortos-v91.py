"""Re-mide los cuatro ejes con las respuestas cortas y decide si siguen midiendo (T55-T58).

# Que hace

1. **T55/T58 · `capacidad_solo_tejido`** con las respuestas cortas sobre el banco ciego, a `k = 2`
   (el tamaño que el tejido usa) y con el control negativo desplazado (R92).
2. **T55 · `cobertura_coste`** con las respuestas cortas, misma fórmula y mismo router.
3. **T57 · la coherencia** — el denominador nuevo contra el viejo, **sin mezclarlos** (R123).
4. **T56 · el control negativo por eje**, re-hecho con estas notas.
5. **T60 · la ganancia por categoría** (R115), con el criterio ≥3 con ≥+6 declarado sin mover.

# Por que no se toca la fórmula

Este script **no escribe** `compute-capacity.py` ni recablea ningún eje: mide y publica. Lo que
cambie la fórmula tiene que pasar por su ADR, y R144 ya dijo lo que hay que hacer con el eje de
cobertura. Aqui se responde a la pregunta «siguen midiendo si las respuestas son cortas?».

Uso::

    .venv/Scripts/python.exe scripts/analiza-ejes-cortos-v91.py
"""

from __future__ import annotations

import importlib.util
import json
import random
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

_spec = importlib.util.spec_from_file_location("_med82", RAIZ / "scripts" / "measure-ejes-v82.py")
if _spec is None or _spec.loader is None:
    raise SystemExit("no se puede cargar measure-ejes-v82.py")
_med = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_med)

from hecate.runtime import agregacion as ag  # noqa: E402
from hecate.runtime.task_judge import TaskJudge  # noqa: E402

UMBRAL = _med.UMBRAL_RESUELTA
SEMILLA = 91
CONSULTADAS = 2  # R140: el tamano que el tejido usa desde la ronda 90
CRITERIO_CATEGORIAS = 3  # R115
CRITERIO_PUNTOS = 6.0  # R115


def _normalizar(texto: str) -> str:
    """Forma canonica para contar repeticiones, igual que `measure-ejes-v82`."""
    return " ".join(texto.lower().split())


def _cargar() -> tuple[dict[str, dict], dict[str, dict[str, dict]], list[str]]:
    """Tareas por id, respuestas `tarea -> celula -> fila`, y el orden de celulas del pool."""
    crudo = json.loads((EJEMPLOS / "ejes-cortos-v91.json").read_text(encoding="utf-8"))
    pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
    orden = sorted(pool["notas_por_celda"], key=lambda c: -float(pool["notas_por_celda"][c]))
    tareas = {str(k): v for k, v in crudo["metadatos_de_tarea"].items()}
    respuestas: dict[str, dict[str, dict]] = {}
    for celula, filas in crudo["respuestas"].items():
        for ident, fila in filas.items():
            respuestas.setdefault(ident, {})[celula] = dict(fila, celda=celula)
    return tareas, respuestas, orden


def _medir(
    juez: TaskJudge,
    tareas: dict[str, dict],
    respuestas: dict[str, dict[str, dict]],
    orden: list[str],
    *,
    desplazamiento: int = 0,
) -> dict[str, object]:
    """Resueltas del tejido y del router, tokens, y el eje de capacidad (R118)."""
    ids = sorted(tareas)
    solo_tejido = solo_router = ambas = ninguna = 0
    resueltas_tejido = resueltas_router = tokens = tokens_router = 0
    for posicion, ident in enumerate(ids):
        fuente = ids[(posicion + desplazamiento) % len(ids)] if desplazamiento else ident
        disponibles = [c for c in orden if c in respuestas.get(fuente, {})]
        if not disponibles:
            continue
        consulta = disponibles[:CONSULTADAS]
        filas = [dict(respuestas[fuente][c], celda=c) for c in consulta]
        original = tareas[ident]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        conf = max(float(respuestas[fuente][c]["confianza"]) for c in consulta)
        compuesta = ag.sintesis_por_tipo(filas, tipo=str(original["categoria"]))
        # El router es **la primera celula sola**, no el ganador por self-consistency. Es la
        # definicion de la ronda 90 (`build-eje-capacidad-v90.py:69`) y no se cambia: con otra, la
        # cifra no seria comparable y el delta no se podria atribuir al formato.
        fila_router = respuestas[fuente][disponibles[0]]
        nota_tejido = juez.puntuar_una(
            ident, compuesta.respuesta, referencia, keywords, calibracion=conf
        ).nota
        nota_router = juez.puntuar_una(
            ident,
            str(fila_router["respuesta"]),
            referencia,
            keywords,
            calibracion=float(fila_router["confianza"]),
        ).nota
        rt, rr = nota_tejido >= UMBRAL, nota_router >= UMBRAL
        if rt and not rr:
            solo_tejido += 1
        elif rr and not rt:
            solo_router += 1
        elif rt:
            ambas += 1
        else:
            ninguna += 1
        resueltas_tejido += int(rt)
        resueltas_router += int(rr)
        tokens += sum(int(respuestas[fuente][c]["tokens"]) for c in consulta)
        tokens_router += int(fila_router["tokens"])
    denominador = solo_tejido + solo_router
    return {
        "solo_tejido": solo_tejido,
        "solo_router": solo_router,
        "ambas": ambas,
        "ninguna": ninguna,
        "discordantes": denominador,
        "resueltas_tejido": resueltas_tejido,
        "resueltas_router": resueltas_router,
        "tokens": tokens,
        "tokens_router": tokens_router,
        "tokens_por_tarea": round(tokens / max(len(ids), 1), 2),
        "estado": round(solo_tejido / denominador, 6) if denominador else 0.5,
    }


def _p_dos_colas(a: int, b: int) -> float:
    """`p` exacta de McNemar de dos colas sobre los discordantes.

    La cola se toma por el **menor** de los dos conteos, que es lo que hace simetrico el test y lo
    que usa `measure-ejes-v82.binomial` (la misma funcion que dio `p = 0,7266` para 3 contra 5). La
    version anterior sumaba media distribucion y devolvia 1,0 para 4 contra 0: un `p` que no era.
    """
    total = a + b
    if total == 0:
        return 1.0
    menor = min(a, b)
    cola = sum(_binom(total, k) for k in range(menor + 1)) / (2**total)
    return round(min(1.0, 2 * cola), 6)


def _binom(n: int, k: int) -> int:
    """Coeficiente binomial exacto, sin coma flotante."""
    if k < 0 or k > n:
        return 0
    resultado = 1
    for i in range(min(k, n - k)):
        resultado = resultado * (n - i) // (i + 1)
    return resultado


def _categoria(
    juez: TaskJudge,
    tareas: dict[str, dict],
    respuestas: dict[str, dict[str, dict]],
    orden: list[str],
) -> dict[str, dict[str, object]]:
    """T60: ganancia por categoria del tejido sobre el router, con el criterio de R115."""
    por_categoria: dict[str, dict[str, float]] = {}
    for ident in sorted(tareas):
        disponibles = [c for c in orden if c in respuestas.get(ident, {})]
        if not disponibles:
            continue
        consulta = disponibles[:CONSULTADAS]
        filas = [dict(respuestas[ident][c], celda=c) for c in consulta]
        original = tareas[ident]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        conf = max(float(respuestas[ident][c]["confianza"]) for c in consulta)
        compuesta = ag.sintesis_por_tipo(filas, tipo=str(original["categoria"]))
        fila_router = respuestas[ident][disponibles[0]]
        n_tejido = juez.puntuar_una(
            ident, compuesta.respuesta, referencia, keywords, calibracion=conf
        ).nota
        n_router = juez.puntuar_una(
            ident,
            str(fila_router["respuesta"]),
            referencia,
            keywords,
            calibracion=float(fila_router["confianza"]),
        ).nota
        cat = str(original["categoria"])
        fila = por_categoria.setdefault(cat, {"n": 0, "tejido": 0.0, "router": 0.0})
        fila["n"] += 1
        fila["tejido"] += n_tejido
        fila["router"] += n_router
    resultado: dict[str, dict[str, object]] = {}
    for cat, fila in sorted(por_categoria.items()):
        n = max(int(fila["n"]), 1)
        t = float(fila["tejido"]) / n
        r = float(fila["router"]) / n
        resultado[cat] = {
            "n": int(fila["n"]),
            "tejido": round(t, 4),
            "router": round(r, 4),
            "ganancia": round(t - r, 4),
            "puntos": round((t - r) * 100, 2),
        }
    return resultado


def main() -> int:
    """Mide los cuatro ejes con las respuestas cortas y publica el resultado."""
    tareas, respuestas, orden = _cargar()
    juez = TaskJudge()

    real = _medir(juez, tareas, respuestas, orden)
    rng = random.Random(SEMILLA)  # noqa: S311 - desplazamiento del control, no criptografia
    controles = [
        _medir(juez, tareas, respuestas, orden, desplazamiento=rng.randrange(1, len(tareas)))[
            "estado"
        ]
        for _ in range(5)
    ]
    barajado = statistics.fmean(controles)
    desenlace = _med.desenlace(float(real["estado"]), barajado, "capacidad")
    p = _p_dos_colas(int(real["solo_tejido"]), int(real["solo_router"]))

    # El eje de cobertura con estas mismas respuestas: el MISMO cociente que la ronda 90.
    # El denominador de referencia es **la primera celula sola** y sus propios tokens. La version
    # anterior dividia los tokens totales por `CONSULTADAS`, que supone que el router gasta la media
    # de las dos celulas; no la gasta, porque la primera es la mas verbosa. Eso cambiaba el
    # denominador sin declararlo, que es el defecto que este repositorio ha documentado tres veces.
    router = {
        "resueltas": int(real["resueltas_router"]),
        "tokens": int(real["tokens_router"]),
    }
    router["valor"] = (
        round(router["resueltas"] / (router["tokens"] / 1000), 4) if router["tokens"] else 0.0
    )
    tejido = (
        round(int(real["resueltas_tejido"]) / (int(real["tokens"]) / 1000), 4)
        if real["tokens"]
        else 0.0
    )
    cobertura = round(min(1.0, tejido / router["valor"]), 6) if router["valor"] else 0.0

    categorias = _categoria(juez, tareas, respuestas, orden)
    categorias_que_ganan = sum(
        1
        for f in categorias.values()
        if float(f["ganancia"]) > 0 and float(f["puntos"]) >= CRITERIO_PUNTOS
    )
    r115 = categorias_que_ganan >= CRITERIO_CATEGORIAS

    artefacto = {
        "generado_por": "scripts/analiza-ejes-cortos-v91.py",
        "reglas": "R92, R115, R118, R123, R126, R144",
        "volcado": "examples/ejes-cortos-v91.json",
        "banco": "examples/ciego-1-v82.json",
        "formato": "corto",
        "consultadas": CONSULTADAS,
        "umbral_de_resuelta": UMBRAL,
        "juez": "TaskJudge de tres componentes (el vigente, R138)",
        "capacidad_solo_tejido": {
            **real,
            "p_dos_colas": round(p, 6),
            "control_negativo": round(barajado, 6),
            "desenlace": desenlace,
            "medible": p < 0.05 and int(real["discordantes"]) > 0,
            "por_que": (
                "sin discordantes el eje no distingue el tejido del router: es `no medible` "
                "por R126, "
                "no un cero"
                if int(real["discordantes"]) == 0
                else f"p = {p:.4f} sobre {real['discordantes']} discordantes"
            ),
        },
        "cobertura_coste": {
            "tejido": tejido,
            "router": router,
            "estado": cobertura,
            "nota": (
                "mismo cociente que la ronda 90, con respuestas cortas y k = 2. La inversion "
                "en k se midio en la fase 4 (curva-eje-v91.json) y no depende del formato"
            ),
        },
        "coherencia": {
            "denominador_viejo": 3,
            "denominador_nuevo": CONSULTADAS,
            "se_mezclan": False,
            "nota": (
                "el denominador cambia de 3 a 2 con el tamano de la consulta; R123 prohibe "
                "comparar "
                "las dos cifras, asi que solo se publica la del denominador vigente"
            ),
        },
        "ganancia_por_categoria": {
            "criterio": f">={CRITERIO_CATEGORIAS} categorias con >={CRITERIO_PUNTOS} puntos (R115)",
            "categorias_que_ganan": categorias_que_ganan,
            "cumple": r115,
            "detalle": categorias,
        },
        "t59": {
            "medido": False,
            "motivo": "banco compuesto de 61 tareas x 4 configuraciones: 244 gen declaradas",
            "comando": ".venv/Scripts/python.exe scripts/measure-ejes-cortos-v91.py --compuestas",
        },
    }
    destino = EJEMPLOS / "ejes-cortos-analisis-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _imprimir(artefacto)
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


def _imprimir(d: dict) -> None:
    """Las tablas que el operador lee."""
    c = d["capacidad_solo_tejido"]
    print("=== T55/T58 · capacidad_solo_tejido con respuestas cortas ===")
    print(
        f"  estado {float(c['estado']):.4f} · solo_tejido {c['solo_tejido']} · "
        f"solo_router {c['solo_router']} · ambas {c['ambas']}"
    )
    print(f"  discordantes {c['discordantes']} · p = {c['p_dos_colas']} · {c['desenlace']}")
    print(
        f"  tokens/tarea {c['tokens_por_tarea']} (k={d['consultadas']}) · medible: {c['medible']}"
    )

    co = d["cobertura_coste"]
    print("\n=== T55 · cobertura_coste con respuestas cortas ===")
    print(f"  tejido {co['tejido']} / router {co['router']['valor']} = estado {co['estado']}")

    print("\n=== T60 · ganancia por categoria (R115) ===")
    for cat, f in d["ganancia_por_categoria"]["detalle"].items():
        print(
            f"  {cat:18s} n={f['n']:3d} tejido {f['tejido']:.4f} router {f['router']:.4f} "
            f"= {f['puntos']:+.2f} pts"
        )
    g = d["ganancia_por_categoria"]
    print(f"  cumplen {g['categorias_que_ganan']} de {CRITERIO_CATEGORIAS} · R115: {g['cumple']}")


if __name__ == "__main__":
    sys.exit(main())
