#!/usr/bin/env python
"""The seven predictions of round 100, sealed before the first translation (R12, R72).

# What is sealed, and what is not

`examples/predicciones-v100.json` holds the **body** and its `sha256`. The **verdict lives outside**
that file, in `examples/predicciones-v100-resultado.json`, which cites the seal. If the verdict were
inside, the seal would stop sealing: anybody could edit the prediction after seeing the number.

# The canonical serialisation, named so the seal can be recomputed

    sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))

With the default separators the hash does not reproduce, and a seal nobody can recompute is not a
seal (the lesson the creativity bank already paid for).

# Commands

    python scripts/predicciones-v100.py --sella
    python scripts/predicciones-v100.py --verifica
    python scripts/predicciones-v100.py --autoprueba
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
SELLADO: Final[Path] = EJ / "predicciones-v100.json"
SERIALIZACION: Final[str] = (
    "sha256(json.dumps(cuerpo, sort_keys=True, separators=(',', ':'), ensure_ascii=False)"
    ".encode('utf-8')).hexdigest()"
)

#: The seven predictions, written before the first word is translated.
PREDICCIONES: Final[list[dict[str, str]]] = [
    {
        "id": "P1",
        "que": "la fase 1 traduce al menos 50 000 palabras y al menos 40 documentos cruzan el "
        "umbral",
        "prediccion": "el censo de cierre publica >= 50 000 palabras traducidas y >= 40 "
        "documentos que cruzaron el umbral de espanol a ingles",
        "criterio": "palabras_traducidas >= 50000 y documentos_que_cruzaron >= 40",
        "se_falsifica_si": "el ritmo real queda por debajo de 25 000 palabras: entonces el "
        "plan de la ronda 101 se rehace con la cifra medida, no con la "
        "estimada",
        "comando": "python scripts/idioma-v100.py --censo",
        "por_que_se_espera": "la fase 1 dispone de ~25 h de las 62 de la ronda, y a 2 500 "
        "palabras por hora efectivas son ~62 500 palabras, que es el 8,3 "
        "% de las 754 357 de deuda",
    },
    {
        "id": "P2",
        "que": "el censo baja de 942 a 902 documentos por encima del umbral o menos",
        "prediccion": "documentos_por_encima_al_cerrar <= 902",
        "criterio": "por_encima_despues <= 902 sobre los mismos 1 013 documentos versionados",
        "se_falsifica_si": "no baja: la traduccion no cruzo el umbral y los lotes se "
        "revierten, porque un lote que no mueve el censo es una revision y "
        "no una traduccion (R189)",
        "comando": "python scripts/idioma-v100.py --censo",
        "por_que_se_espera": "40 documentos que cruzan el umbral es el suelo de P1, y 942 "
        "menos 40 es 902",
    },
    {
        "id": "P3",
        "que": "con GPU, el arnes es al menos el 50 % de la peticion",
        "prediccion": "el arnes (tokenizacion + detraccion + red) es >= 50 % de la latencia "
        "total con la GPU encendida: 35,94 ms de arnes contra ~30,87 ms de "
        "inferencia",
        "criterio": "cuota_del_arnes_pct >= 50 con la GPU encendida y medido, no derivado",
        "se_falsifica_si": "la cuota baja del 30 %: entonces el cuello no es el arnes y el "
        "plan de optimizacion cambia de dueno",
        "comando": "python scripts/arnes-v100.py --mide",
        "por_que_se_espera": "la inferencia cae de 324,00 a ~30,87 ms por el factor 10,4945 "
        "medido, y el arnes no cambia; la aritmetica esta en el prompt "
        "100 seccion 3.5",
    },
    {
        "id": "P4",
        "que": "dos procesos GPU+CPU dan un agregado de al menos 1,05x el de uno solo",
        "prediccion": "tokens_s_agregado_dos_procesos / tokens_s_uno_solo >= 1,05",
        "criterio": "el cociente del agregado sobre el individual es >= 1,05 con el reparto "
        "declarado",
        "se_falsifica_si": "el cociente queda por debajo de 1,00: la contencion se come la "
        "ganancia, se publica la bajada (R11) y no se cablea (R164)",
        "comando": "python scripts/laboratorio-v100.py --dos-procesos",
        "por_que_se_espera": "el motor es de 0,5 B y la tarjeta tiene 4 613 MiB asignables: un "
        "segundo proceso en CPU no deberia competir por la VRAM, solo por "
        "el bus",
    },
    {
        "id": "P5",
        "que": "el censo de lo escrito y no cableado encuentra al menos 5 modulos huerfanos",
        "prediccion": "modulos_huerfanos >= 5",
        "criterio": "cada modulo con simbolo publico y cero llamadas fuera de su modulo, "
        "contado y publicado (R193)",
        "se_falsifica_si": "salEN menos de 5: entonces la heuristica del censo es la que "
        "falla, no el arbol, y eso se publica en vez de ajustar el umbral",
        "comando": "python scripts/auditoria-v100.py --huerfanos",
        "por_que_se_espera": "ya hay tres candidatos nombrados en el prompt: "
        "`kv_cache::quantize` con tests y cero llamadas, `npu_tops` con "
        "escritor y cero sondas, `host_guard` con umbrales y cero "
        "limites",
    },
    {
        "id": "P6",
        "que": "la capacidad de cierre es al menos 70,92 y se emite minor",
        "prediccion": "capacidad_al_cerrar >= 70.92 y la etiqueta es v4.4.0",
        "criterio": "capacidad >= 70,92 y R38 cobrado (+2,00 sobre la base de 68,92)",
        "se_falsifica_si": "queda por debajo: el release es parche y se publica el reparto de "
        "lo que falt6, con el item y su margen, no un numero suelto",
        "comando": "python scripts/compute-capacity.py --json",
        "por_que_se_espera": "faltan 0,48 y `versatilidad` sola vale 2,00; pero la ronda 95 ya "
        "perdio 0,159 con un formato y el escenario mas probable es que "
        "cierre plana, y eso se dice al abrir",
    },
    {
        "id": "P7",
        "que": "el iGPU o la NPU dan un backend medido",
        "prediccion": "el iGPU Intel Arc Pro 140T compila SYCL o Vulkan y `--list-devices` lo "
        "nombra, o la NPU publica sus TOPS medidos",
        "criterio": "al menos uno de los dos deja de estar `no medido`, con su sonda y su salida",
        "se_falsifica_si": "los dos quedan `no medido`: se publica `Absent` con el comando que "
        "lo intento y no se finge un backend (R10)",
        "comando": "python scripts/laboratorio-v100.py --inventario",
        "por_que_se_espera": "Vulkan ya enumera las dos GPUs en esta maquina (ronda 99), asi "
        "que el iGPU es el candidato realista; la NPU necesita OpenVINO, "
        "que no esta instalado",
    },
]


def _sellar(cuerpo: object) -> str:
    """The hash of the body, with the separators named so that it is reproducible."""
    texto = json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _leer() -> dict[str, Any]:
    """The sealed artifact as it is on disk."""
    datos: dict[str, Any] = json.loads(SELLADO.read_text(encoding="utf-8"))
    if "cuerpo" not in datos or "sha256_del_cuerpo" not in datos:
        raise SystemExit(f"{SELLADO.name} no tiene `cuerpo` o `sha256_del_cuerpo`")
    return datos


def _tiene_veredicto(nodo: object) -> bool:
    """Whether the body carries a `veredicto` key anywhere."""
    if isinstance(nodo, dict):
        if "veredicto" in nodo:
            return True
        return any(_tiene_veredicto(valor) for valor in nodo.values())
    if isinstance(nodo, list):
        return any(_tiene_veredicto(elemento) for elemento in nodo)
    return False


def sella() -> int:
    """Write the seal over the current body."""
    cuerpo = {"predicciones": PREDICCIONES}
    documento = {
        "_about": (
            "Las siete predicciones de la ronda 100, selladas antes de la primera traduccion (R12, "
            "R72). El veredicto vive FUERA de este fichero"
        ),
        "_generated_by": "python scripts/predicciones-v100.py --sella",
        "ronda": 100,
        "fecha_del_sello": "2026-11-17",
        "por_que_antes": (
            "un sello escrito despues de medir no sella: registra lo que ya se sabe. Estas "
            "siete se escribieron antes de traducir una palabra y antes de encender el laboratorio"
        ),
        "cuerpo": cuerpo,
        "veredicto_fuera_del_sello": "examples/predicciones-v100-resultado.json",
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
    """Recompute the seal and compare it with the published one."""
    datos = _leer()
    recalculado = _sellar(datos["cuerpo"])
    publicado = str(datos["sha256_del_cuerpo"])
    if recalculado != publicado:
        print(f"  x sello roto: publicado {publicado[:16]}… recalculado {recalculado[:16]}…")
        return 1
    if _tiene_veredicto(datos["cuerpo"]):
        print("  x el cuerpo lleva `veredicto`: el sello dejaria de sellar (R72)")
        return 1
    cuantas = len((datos["cuerpo"] or {}).get("predicciones") or [])
    print(f"  . sello intacto: {publicado[:16]}…")
    print(f"  . {cuantas} predicciones selladas antes de medir")
    return 0


def autoprueba() -> int:
    """Prove that the seal bites: a body with the verdict inside must break it."""
    datos = _leer()
    roto = json.loads(json.dumps(datos["cuerpo"]))
    roto["predicciones"][0]["veredicto"] = "confirmada"
    if _sellar(roto) == str(datos["sha256_del_cuerpo"]):
        print("  x la autoprueba no cambia el sello, asi que el sello no sella")
        return 1
    if not _tiene_veredicto(roto):
        print("  x la autoprueba no detecta el veredicto dentro")
        return 1
    print("  . autoprueba: meter el veredicto dentro rompe el sello y lo detecta")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Seal, verify, or self-test."""
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--sella", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    grupo.add_argument("--autoprueba", action="store_true")
    args = parser.parse_args(argv)
    if args.sella:
        return sella()
    if args.verifica:
        return verifica()
    return autoprueba()


if __name__ == "__main__":
    sys.exit(main())
