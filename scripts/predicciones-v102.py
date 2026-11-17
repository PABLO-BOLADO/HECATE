"""Round 102 · the seven predictions, sealed before the first measurement (T8, R12, R72, R126).

# Why the seal exists, and why the verdict does not travel inside it

A prediction written after seeing the number is not a prediction. `examples/predicciones-v102.json`
holds the **body** and its `sha256`. The **verdict lives outside**, in
`examples/predicciones-v102-resultado.json`, which **cites** the seal. Injecting a verdict into the
body changes the hash and destroys the proof that the predictions came first — `--autoprueba`
demonstrates exactly that.

# The canonical serialisation, named so that the seal can be recomputed

    sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))

With the default separators the hash does not reproduce, and a seal nobody can recompute is not a
seal — it is a number someone typed. Round 86 paid for that lesson once already.

# Every prediction declares its resolution before it is measured (R126)

P3 is the only one with a statistical resolution: an ECE on the **holdout half**, `n = 420`, with a
1 000-replica bootstrap. P5 counts firings out of 840, so its minimum detectable difference is **one
response** and the artefact publishes the **count**, not a rounded percentage.

Usage:
    python scripts/predicciones-v102.py --sella
    python scripts/predicciones-v102.py --verifica
    python scripts/predicciones-v102.py --autoprueba
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SELLADO: Final[Path] = EJ / "predicciones-v102.json"

#: The serialisation the seal is computed with, named so a third party can redo it.
SERIALIZACION: Final[str] = (
    'sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))'
)

PREDICCIONES: Final[tuple[dict[str, Any], ...]] = (
    {
        "id": "P1",
        "prediccion": (
            "`origin/main` queda en el mismo commit que `HEAD` y el log acaba [176/176]"
        ),
        "criterio_de_falsacion": (
            "no cuadra -> el push se rechazo y se publica el motivo literal del hook"
        ),
        "que_la_mide": "git ls-remote origin main, contrastado con git rev-parse HEAD",
        "resolucion": {
            "n": 2,
            "unidad": "lecturas (un hash remoto y un hash local)",
            "por_que": (
                "la comparacion es de igualdad exacta, no estadistica: dos lecturas o discrepan o "
                "coinciden, y no hay tercera posibilidad"
            ),
        },
        "lo_que_cuesta_si_falla": (
            "la ronda se para: el remoto no es la verdad y cualquier agente que ramifique de ahi "
            "parte de la ronda 99"
        ),
    },
    {
        "id": "P2",
        "prediccion": (
            "`codebis-101` NO entra en `main`, y sus 16 tests quedan clasificados con dueno"
        ),
        "criterio_de_falsacion": (
            "alguno entra -> la puerta queda roja en el paso 11 (`cargo test --workspace`) y se "
            "revierte en el mismo commit"
        ),
        "que_la_mide": "docs/operations/integracion-p102.md",
        "resolucion": {
            "n": 16,
            "unidad": "tests de la rama",
            "por_que": (
                "16 es el censo completo de la rama, contado desde sus ficheros y no desde el "
                "dosier que los describe"
            ),
        },
        "lo_que_cuesta_si_falla": (
            "ocho tests rojos que reproducen defectos reales entran en `main` y la puerta no puede "
            "terminar en verde"
        ),
    },
    {
        "id": "P3",
        "prediccion": "el ECE de `calibracion` en validacion es <= 0,15",
        "criterio_de_falsacion": (
            "> 0,15 -> la isotonica no generaliza y el item se queda con el juez retirado, con "
            "fecha y criterio (R174)"
        ),
        "que_la_mide": "examples/calibracion-v102.json",
        "resolucion": {
            "n": 420,
            "unidad": "tareas de la mitad de validacion",
            "minimo_detectable": "el publicado por bootstrap de 1 000 remuestreos",
            "por_que": (
                "la mitad de ajuste no se lee: ajustar la isotonica sobre las mismas filas que se "
                "puntuan no es una medida, y la particion se declara antes de mirar el ECE"
            ),
        },
        "lo_que_cuesta_si_falla": (
            "0,04 de peso sigue cobrado con un instrumento retirado, y ahora con una fecha"
        ),
    },
    {
        "id": "P4",
        "prediccion": "el signo de `delta calibracion + delta robustez` es positivo",
        "criterio_de_falsacion": (
            "negativo -> 0,08 de peso se cobraba con un instrumento favorable y SE PUBLICA LA "
            "BAJADA (R11); no se revierte a la ronda 72"
        ),
        "que_la_mide": "examples/retirados-v102.json",
        "resolucion": {
            "n": 840,
            "unidad": "respuestas del banco de 140 tareas",
            "por_que": (
                "es el banco entero el que decide el signo, no una muestra: las 840 filas existen "
                "y se re-puntuan todas"
            ),
        },
        "lo_que_cuesta_si_falla": (
            "la capacidad baja hasta 3,2176 puntos y el release deja de ser minor; se publica igual"
        ),
    },
    {
        "id": "P5",
        "prediccion": "la tasa de disparo con la confianza de log-probabilidad es < 0,60",
        "criterio_de_falsacion": (
            ">= 0,60 -> el umbral 0,7 sigue mal puesto aunque llegue el campo, y se "
            "publica la curva"
        ),
        "que_la_mide": "examples/umbral-v102.json",
        "resolucion": {
            "n": 840,
            "unidad": "oportunidades de revision",
            "minimo_detectable": "una respuesta: se publica la cuenta, no el porcentaje redondeado",
            "por_que": (
                "con n = 840 el minimo detectable es 1/840 y el artefacto publica 391 de 840, no "
                "0,466"
            ),
        },
        "lo_que_cuesta_si_falla": (
            "el desperdicio de coordinacion sigue por encima del 40 % y la capa 5 sigue sin separar"
        ),
    },
    {
        "id": "P6",
        "prediccion": "la capacidad de cierre es >= 70,92 y se emite la `v4.4.0`",
        "criterio_de_falsacion": (
            "< 70,92 -> release parche `v4.3.19` y se publica el reparto de lo que falto, con su "
            "base, sin mover el umbral (R38)"
        ),
        "que_la_mide": "examples/release-v102.json",
        "resolucion": {
            "n": 1,
            "unidad": "cifra de capacidad a cuatro decimales",
            "por_que": (
                "R38 pide +2,00 sobre 68,92; el movimiento minimo que cambia el veredicto es 0,01 "
                "y el umbral no se mueve, asi que la resolucion es la del decimal publicado"
            ),
        },
        "lo_que_cuesta_si_falla": (
            "la ronda cierra sin minor, y el techo cobrable de 20,56 dice cuanto queda por cobrar"
        ),
    },
    {
        "id": "P7",
        "prediccion": "el pendiente de generacion cierra en 0 desde 80",
        "criterio_de_falsacion": (
            "> 0 -> R124 sigue con deuda y se publica el bloque con su razon y su comando"
        ),
        "que_la_mide": "examples/presupuesto-v102.json",
        "resolucion": {
            "n": 80,
            "unidad": "generaciones pendientes",
            "por_que": (
                "devolver exige declarar por que; un bloque devuelto sin razon es un bloque no "
                "ejecutado con otro nombre"
            ),
        },
        "lo_que_cuesta_si_falla": (
            "la 103 abre con deuda y R124 vuelve a morder, que es el defecto que la 100 "
            "encontro en su propia tabla"
        ),
    },
)


def _sellar(cuerpo: object) -> str:
    """The hash of the body, with the separators named so that it is reproducible."""
    texto = json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _leer() -> dict[str, Any]:
    """Read the sealed file and refuse one without a body or a hash."""
    datos = json.loads(SELLADO.read_text(encoding="utf-8"))
    if "cuerpo" not in datos or "sha256_del_cuerpo" not in datos:
        msg = f"{SELLADO.name} no tiene `cuerpo` o `sha256_del_cuerpo`"
        raise SystemExit(msg)
    return datos


def _tiene_veredicto(nodo: object) -> bool:
    """Whether a verdict has been smuggled into the sealed body."""
    if isinstance(nodo, dict):
        if "veredicto" in nodo:
            return True
        return any(_tiene_veredicto(v) for v in nodo.values())
    if isinstance(nodo, list):
        return any(_tiene_veredicto(elemento) for elemento in nodo)
    return False


def sella(fecha: str = "2026-11-17") -> int:
    """Write the seal over the current body."""
    cuerpo = {"predicciones": PREDICCIONES}
    documento = {
        "_about": (
            "Las siete predicciones de la ronda 102, selladas antes de la primera medicion (R12, "
            "R72). El veredicto vive FUERA de este fichero, en "
            "`examples/predicciones-v102-resultado.json`, que cita este sello"
        ),
        "_generated_by": "python scripts/predicciones-v102.py --sella",
        "ronda": 102,
        "fecha_del_sello": fecha,
        "por_que_antes": (
            "la ronda declara 0 generaciones y ninguna medicion se ha hecho todavia: el sello se "
            "escribe antes de la primera, no despues de ver el resultado"
        ),
        "cuerpo": cuerpo,
        "veredicto_fuera_del_sello": "examples/predicciones-v102-resultado.json",
        "serializacion": SERIALIZACION,
        "sha256_del_cuerpo": _sellar(cuerpo),
    }
    SELLADO.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"  escrito {SELLADO.relative_to(RAIZ)}")
    print(f"  sha256 del cuerpo: {documento['sha256_del_cuerpo']}")
    print(f"  {len(PREDICCIONES)} predicciones selladas")
    return 0


def verifica() -> int:
    """Recompute the seal, compare it with the published one and refuse a verdict inside."""
    datos = _leer()
    recalculado = _sellar(datos["cuerpo"])
    publicado = str(datos["sha256_del_cuerpo"])
    if recalculado != publicado:
        print(f"  x sello roto: publicado {publicado[:16]}... recalculado {recalculado[:16]}...")
        return 1
    if _tiene_veredicto(datos["cuerpo"]):
        print("  x el cuerpo lleva `veredicto`: el sello dejaria de sellar (R72)")
        return 1
    cuerpo = datos["cuerpo"] or {}
    cuantas = len(cuerpo.get("predicciones") or [])
    if cuantas != 7:
        print(f"  x el sello cubre {cuantas} predicciones y la ronda declara siete")
        return 1
    sin_resolucion = [
        str(p.get("id")) for p in cuerpo["predicciones"] if not (p.get("resolucion") or {}).get("n")
    ]
    if sin_resolucion:
        print(f"  x predicciones sin resolucion declarada (R126): {', '.join(sin_resolucion)}")
        return 1
    print(f"  . sello intacto: {publicado[:16]}...")
    print(f"  . {cuantas} predicciones selladas antes de la primera medicion")
    print(f"  . el veredicto vive en {datos['veredicto_fuera_del_sello']} y cita el sello")
    return 0


def autoprueba() -> int:
    """Show that a verdict inside the body breaks the seal, and that the original still verifies."""
    datos = _leer()
    publicado = str(datos["sha256_del_cuerpo"])
    if verifica() != 0:
        print("  x el sello no verifica ni siquiera antes de la prueba")
        return 1
    roto = json.loads(json.dumps(datos["cuerpo"]))
    roto["predicciones"][0]["veredicto"] = "cumplida"
    recalculado = _sellar(roto)
    if recalculado == publicado:
        print("  x inyectar un veredicto no cambio el hash: el sello no cubre el cuerpo")
        return 1
    print(f"  . inyectar un veredicto rompe el sello: {publicado[:16]}... -> {recalculado[:16]}...")
    print("  . el fichero original sigue intacto: la prueba no lo escribio")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Dispatch to sealing, verification or the self-test."""
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--sella", action="store_true", help="escribe el sello")
    grupo.add_argument("--verifica", action="store_true", help="recalcula el sello")
    grupo.add_argument("--autoprueba", action="store_true", help="demuestra que el sello sella")
    args = parser.parse_args(argv)
    if args.sella:
        return sella()
    if args.verifica:
        return verifica()
    return autoprueba()


if __name__ == "__main__":
    sys.exit(main())
