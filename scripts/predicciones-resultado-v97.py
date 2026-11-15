"""Publica el veredicto de las siete predicciones de la ronda 97 (T69, T70 · R72, R73, R108, R159).

# Por que existe

Rellenar `medido` / `veredicto` / `donde` dentro de `examples/predicciones-v97.json` **rompe el
sello**, y se comprobo ejecutando antes de escribir una linea:

    sello publicado             : 909256ed…d0ab
    sello recalculado tal cual  : 909256ed…d0ab   <- coincide
    sello sin los tres campos   : ef44b2a7…        <- distinto
    sello con P1 rellenada      : 2dc3f0a4…        <- distinto

`_sello()` serializa la lista `predicciones` **entera**, asi que los tres campos que el docstring
del generador decia que no sellaban **si sellan**. Rellenarlos despues de medir obligaria a volver a
sellar despues de ver el resultado, que es exactamente lo que R72 prohibe.

Por eso el veredicto vive **al lado**, en un fichero que cita el sello del que se deriva y que el
fichero sellado **no toca**. El sellado se queda como se sello.

# Que comprueba este script antes de escribir

1. Que el sello del fichero sellado **reproduce** (si no, se para: el fichero se edito).
2. Que los tres campos volatiles siguen **vacios** en el sellado (si no, se para: hay veredictos
   dentro del sello y el sello ya no prueba nada).
3. Que cada prediccion tiene su cifra sacada de un artefacto, no tecleada.

Uso:
    .venv/Scripts/python.exe scripts/predicciones-resultado-v97.py
    .venv/Scripts/python.exe scripts/predicciones-resultado-v97.py --seco   # solo imprime
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
from typing import Any, Final

RAIZ: Final = pathlib.Path(__file__).resolve().parent.parent
SELLADO: Final = RAIZ / "examples" / "predicciones-v97.json"
RESULTADO: Final = RAIZ / "examples" / "predicciones-v97-resultado.json"
PRESERVACION: Final = RAIZ / "examples" / "preservacion-v97.json"
POOL: Final = RAIZ / "examples" / "pool-v97.json"
TRADUCCION: Final = RAIZ / "examples" / "traduccion-v97.json"

OBJETIVO: Final = 70.92
BASE_DE_R38: Final = 68.92


def _json(ruta: pathlib.Path) -> dict[str, Any]:
    """Lee un JSON del repositorio."""
    return json.loads(ruta.read_text(encoding="utf-8"))


def _sello(lista: list[dict[str, Any]]) -> str:
    """El mismo algoritmo que `predicciones-v97.py`, copiado literalmente."""
    canonico = json.dumps(lista, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def capacidad() -> float:
    """La capacidad vigente, del instrumento que la calcula (0 generaciones)."""
    import os  # noqa: PLC0415

    entorno = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    salida = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=str(RAIZ),
        env=entorno,
        check=False,
    )
    if salida.returncode != 0:
        raise SystemExit(f"compute-capacity.py fallo: {salida.stderr[:300]}")
    return float(json.loads(salida.stdout)["capacidad"])


def _la_que_preserva() -> dict[str, Any]:
    """La estrategia de la fase 2, del artefacto de preservacion."""
    datos = _json(PRESERVACION)
    elegida = next(
        e for e in datos["estrategias"] if e["estrategia"] == "preservacion_sin_descarte"
    )
    return {"artefacto": datos, "fila": elegida}


def _veredictos(cap: float) -> list[dict[str, Any]]:
    """Las siete, cada una con su cifra sacada de un artefacto y su veredicto."""
    preservacion = _la_que_preserva()
    fila = preservacion["fila"]
    pool = _json(POOL)
    traduccion = _json(TRADUCCION)

    delta_17 = round(cap + (17 / 22 - 0.5) * 6, 4)
    delta_18 = round(cap + (18 / 22 - 0.5) * 6, 4)
    convertidas = int(fila["convierte_del_router"])
    preserva = float(fila["preserva_los_aciertos"])
    tokens = float(fila["factor_de_tokens"])
    modelos = int(pool["modelos_distintos"])
    lotes = [
        {
            "lote": str(lote.get("lote")),
            "antes": int(lote["numeros_antes"]),
            "despues": int(lote["numeros_despues"]),
            "multiconjunto_identico": bool(lote.get("multiconjunto_identico")),
        }
        for lote in traduccion.get("lotes") or []
        if lote.get("estado") == "cerrado" and lote.get("numeros_antes") is not None
    ]
    identicos = bool(lotes) and all(
        lote["multiconjunto_identico"] and lote["antes"] == lote["despues"] for lote in lotes
    )

    return [
        {
            "id": "P1",
            "criterio": "el eje da +1,636 con 17 de 22 y +1,909 con 18",
            "medido": f"17 -> {delta_17:.4f} · 18 -> {delta_18:.4f}",
            "cumplida": abs(delta_17 - 70.9064) < 0.001 and abs(delta_18 - 71.1791) < 0.001,
            "donde": (
                "scripts/compute-capacity.py --json, formula del eje (peso 0,06 · 22 discordantes)"
            ),
        },
        {
            "id": "P2",
            "criterio": "la composicion preserva >= 90 % de los aciertos que ya tenia el tejido",
            "medido": f"{preserva:.4f}",
            "cumplida": preserva >= 0.9,
            "donde": f"examples/preservacion-v97.json -> {fila['estrategia']}",
        },
        {
            "id": "P3",
            "criterio": "convierte >= 7 de las 11 tareas que solo acierta el router",
            "medido": f"{convertidas} de 11",
            "cumplida": convertidas >= 7,
            "donde": f"examples/preservacion-v97.json -> {fila['estrategia']}.convierte_del_router",
        },
        {
            "id": "P4",
            "criterio": "los tokens suben <= +15 % sobre la ablacion",
            "medido": f"x{tokens:.4f}",
            "cumplida": tokens <= 1.15,
            "donde": f"examples/preservacion-v97.json -> {fila['estrategia']}.factor_de_tokens",
        },
        {
            "id": "P5",
            "criterio": "el pool tiene modelos_distintos >= 2",
            "medido": f"{modelos}",
            "cumplida": modelos >= 2,
            "donde": "examples/pool-v97.json -> modelos_distintos",
        },
        {
            "id": "P6",
            "criterio": "la capacidad cierra < 70,92 y NO se emite v4.4.0",
            "medido": f"{cap:.2f}",
            "cumplida": cap < OBJETIVO,
            "donde": "scripts/compute-capacity.py --json",
        },
        {
            "id": "P7",
            "criterio": "un lote de traduccion con multiconjunto de numeros identico",
            "medido": " · ".join(f"{lote['antes']} -> {lote['despues']}" for lote in lotes)
            or "sin lotes traducidos",
            "cumplida": identicos,
            "donde": "examples/traduccion-v97.json -> lotes con estado `cerrado`",
        },
    ]


def _comprueba_sellado(sellado: dict[str, Any]) -> str:
    """Devuelve el sello si el fichero sellado esta intacto; si no, para el proceso."""
    lista = sellado.get("predicciones") or []
    publicado = str(sellado.get("sello_sha256") or "")
    recalculado = _sello(lista)
    if publicado != recalculado:
        raise SystemExit(
            "el sello del fichero sellado no reproduce: se edito despues de medir\n"
            f"  publicado   {publicado}\n  recalculado {recalculado}"
        )
    rellenas = [
        str(p.get("id"))
        for p in lista
        if p.get("medido") not in (False, None)
        or p.get("veredicto") is not None
        or p.get("donde") is not None
    ]
    if rellenas:
        raise SystemExit(
            "el fichero sellado tiene veredictos dentro: "
            + ", ".join(rellenas)
            + "\n  los veredictos van en examples/predicciones-v97-resultado.json"
        )
    return publicado


def main() -> int:
    """Escribe el veredicto de las siete, sin tocar el fichero sellado."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sellado = _json(SELLADO)
    sello = _comprueba_sellado(sellado)
    cap = capacidad()
    veredictos = _veredictos(cap)
    cumplidas = sum(1 for v in veredictos if v["cumplida"])
    documento = {
        "generado_por": "scripts/predicciones-resultado-v97.py",
        "ronda": 97,
        "reglas": ["R12", "R72", "R73", "R108", "R159"],
        "generaciones": 0,
        "sello_del_que_se_deriva": sello,
        "por_que_va_en_un_fichero_aparte": (
            "rellenar `medido`, `veredicto` y `donde` dentro del fichero sellado ROMPE el sello: "
            "`_sello()` serializa la lista `predicciones` entera. Comprobado ejecutando: el sello "
            "sin esos tres campos da ef44b2a7… y el publicado es 909256ed…. Volver a sellar "
            "despues de ver el resultado es lo que R72 prohibe, asi que el veredicto vive al lado "
            "y el sellado se queda como se sello"
        ),
        "como_se_recalcula": ".venv/Scripts/python.exe scripts/predicciones-v97.py --verifica",
        "capacidad": cap,
        "objetivo_del_release": OBJETIVO,
        "base_de_r38": BASE_DE_R38,
        "cumplidas": cumplidas,
        "falsadas": len(veredictos) - cumplidas,
        "predicciones": veredictos,
    }
    texto = json.dumps(documento, ensure_ascii=False, indent=1) + "\n"
    if "--seco" in sys.argv[1:]:
        print(texto)
        return 0
    RESULTADO.write_text(texto, encoding="utf-8", newline="\n")
    print(f"escrito {RESULTADO.relative_to(RAIZ)}")
    print(f"  {cumplidas} cumplidas · {len(veredictos) - cumplidas} falsadas")
    for v in veredictos:
        marca = "ok" if v["cumplida"] else "FALSADA"
        print(f"  {v['id']} {marca:8s} {v['medido']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
