#!/usr/bin/env python
"""T140 · cada regla nueva, en rojo antes que en verde, y el fichero restaurado exacto.

# El defecto que cierra

Un check que no se ha visto fallar **no se sabe si comprueba**. La ronda 87 encontro tres controles
que publicaban un campo y no lo leian, y la unica forma de distinguir un check vivo de
es romper a proposito aquello que deberia cazar y ver el rojo.

# Como lo hace, y por que asi

Para cada regla:

1. corre el check y exige **verde** sobre el arbol;
2. guarda los bytes exactos del fichero que va a tocar, con su `sha256`;
3. introduce el defecto que la regla existe para cazar;
4. corre el check y exige **rojo**;
5. restaura los bytes guardados y comprueba que el `sha256` **vuelve a ser el mismo**;
6. corre el check otra vez y exige **verde**.

El paso 5 es el que hace que esto no sea teatro: si la restauracion no devuelve el fichero byte a
byte, la prueba se declara `no_restaurado` y **no cuenta como verde**.

# Comandos

    python scripts/rojo-reglas-v99-silicio.py
    python scripts/rojo-reglas-v99-silicio.py --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
PYTHON: Final[Path] = RAIZ / ".venv/Scripts/python.exe"
SALIDA: Final[Path] = RAIZ / "examples" / "rojo-reglas-v99-silicio.json"


def _sha(ruta: Path) -> str:
    """El sha256 de los bytes del fichero, sin normalizar nada."""
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _corre(bandera: str) -> int:
    """El codigo de salida del check de una regla."""
    return subprocess.run(
        [str(PYTHON), "-X", "utf8", "scripts/check-rules.py", f"--solo-{bandera}"],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    ).returncode


@dataclass
class Prueba:
    """Una regla, el fichero que se rompe y como se rompe."""

    regla: str
    bandera: str
    fichero: str
    descripcion_del_defecto: str
    rompe: Any
    restaura: Any
    pasos: list[str] = field(default_factory=list)
    verde_antes: bool = False
    rojo_con_el_defecto: bool = False
    restaurado_byte_a_byte: bool = False
    verde_despues: bool = False
    sha_antes: str = ""
    sha_despues: str = ""

    @property
    def muerde(self) -> bool:
        """Muerde si verde -> rojo -> verde, y el fichero volvio exacto."""
        return (
            self.verde_antes
            and self.rojo_con_el_defecto
            and self.restaurado_byte_a_byte
            and self.verde_despues
        )

    def a_json(self) -> dict[str, Any]:
        """El resultado de la prueba."""
        return {
            "regla": self.regla,
            "bandera": self.bandera,
            "fichero": self.fichero,
            "defecto": self.descripcion_del_defecto,
            "verde_antes": self.verde_antes,
            "rojo_con_el_defecto": self.rojo_con_el_defecto,
            "restaurado_byte_a_byte": self.restaurado_byte_a_byte,
            "verde_despues": self.verde_despues,
            "sha_antes": self.sha_antes,
            "sha_despues": self.sha_despues,
            "muerde": self.muerde,
        }


def _rompe_texto(ruta: Path, viejo: str, nuevo: str) -> bool:
    """Sustituye un texto exacto. Devuelve si encontro algo que sustituir."""
    original = ruta.read_text(encoding="utf-8")
    if viejo not in original:
        return False
    ruta.write_text(original.replace(viejo, nuevo, 1), encoding="utf-8", newline="\n")
    return True


def _prueba_backend() -> Prueba:
    """R184: un artefacto de velocidad sin `backend` es rojo."""
    return Prueba(
        regla="R184",
        bandera="backend-declarado",
        fichero="examples/velocidad-v99.json",
        descripcion_del_defecto="se le quita `backend` al artefacto de velocidad",
        rompe=lambda ruta: _rompe_texto(
            ruta, '"backend": "cuda"', '"backend_borrado_por_la_prueba": "cuda"'
        ),
        restaura=lambda _ruta: None,
    )


def _prueba_instrumento() -> Prueba:
    """R185: un veredicto que dice «en el binario» con `generaciones: 0` es rojo."""
    return Prueba(
        regla="R185",
        bandera="veredicto-con-instrumento",
        fichero="examples/velocidad-v99.json",
        descripcion_del_defecto="se pone `generaciones: 0` y el veredicto dice «en el binario»",
        rompe=lambda ruta: _rompe_texto(ruta, '"generaciones": 3200', '"generaciones": 0'),
        restaura=lambda _ruta: None,
    )


def _prueba_puerta() -> Prueba:
    """R186: un cierre sin `corridas_de_la_puerta` es rojo."""
    return Prueba(
        regla="R186",
        bandera="corridas-de-la-puerta",
        fichero="examples/corridas-puerta-v99.json",
        descripcion_del_defecto="se le quita `corridas_de_la_puerta` al cierre",
        rompe=lambda ruta: _rompe_texto(
            ruta, '"corridas_de_la_puerta"', '"campo_borrado_por_la_prueba"'
        ),
        restaura=lambda _ruta: None,
    )


def _prueba_trama() -> Prueba:
    """R187: un ahorro sin `bytes_de_la_trama` es rojo."""
    return Prueba(
        regla="R187",
        bandera="bytes-de-la-trama",
        fichero="examples/trama-v99.json",
        descripcion_del_defecto="se le quita `bytes_de_la_trama` al artefacto",
        rompe=lambda ruta: _rompe_texto(
            ruta, '"bytes_de_la_trama"', '"campo_borrado_por_la_prueba"'
        ),
        restaura=lambda _ruta: None,
    )


def _prueba_declarado() -> Prueba:
    """R188: un campo `Declared` que enruta sin confirmar es rojo."""
    return Prueba(
        regla="R188",
        bandera="declarado-no-enruta",
        fichero="examples/backend-declarado-v99.json",
        descripcion_del_defecto=(
            "se declara que un campo `Declared` elige motor, sin marcarlo como excepcion"
        ),
        rompe=lambda ruta: _rompe_texto(
            ruta,
            '"estado_en_esta_maquina"',
            '"enruta_un_campo_declarado": true, "estado_en_esta_maquina"',
        ),
        restaura=lambda _ruta: None,
    )


def _ejecuta(prueba: Prueba) -> Prueba:
    """Los seis pasos, con la restauracion comprobada por sha256."""
    ruta = RAIZ / prueba.fichero
    if not ruta.is_file():
        prueba.pasos.append(f"falta {prueba.fichero}: no hay nada que romper")
        return prueba

    prueba.verde_antes = _corre(prueba.bandera) == 0
    prueba.pasos.append(f"1. verde antes: {prueba.verde_antes}")
    prueba.sha_antes = _sha(ruta)
    guardado = ruta.read_bytes()

    try:
        tocado = bool(prueba.rompe(ruta))
        prueba.pasos.append(f"2. defecto introducido: {tocado}")
        if tocado:
            prueba.rojo_con_el_defecto = _corre(prueba.bandera) != 0
        prueba.pasos.append(f"3. rojo con el defecto: {prueba.rojo_con_el_defecto}")
    finally:
        ruta.write_bytes(guardado)

    prueba.sha_despues = _sha(ruta)
    prueba.restaurado_byte_a_byte = prueba.sha_antes == prueba.sha_despues
    prueba.pasos.append(f"4. restaurado byte a byte: {prueba.restaurado_byte_a_byte}")
    prueba.verde_despues = _corre(prueba.bandera) == 0
    prueba.pasos.append(f"5. verde despues: {prueba.verde_despues}")
    return prueba


def main(argv: list[str] | None = None) -> int:
    """Corre las cinco pruebas y publica el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="escribe el artefacto")
    args = parser.parse_args(argv)

    pruebas = [
        _ejecuta(p)
        for p in (
            _prueba_backend(),
            _prueba_instrumento(),
            _prueba_puerta(),
            _prueba_trama(),
            _prueba_declarado(),
        )
    ]
    for prueba in pruebas:
        marca = "MUERDE" if prueba.muerde else "NO MUERDE"
        print(f"  {prueba.regla:<6} {prueba.bandera:<28} {marca}")
        for paso in prueba.pasos:
            print(f"         {paso}")

    muerden = [p.regla for p in pruebas if p.muerde]
    artefacto = {
        "_about": (
            "Las cinco reglas nuevas, rotas a proposito y restauradas byte a byte. Un check que no "
            "se ha visto fallar no se sabe si comprueba"
        ),
        "_generated_by": "python scripts/rojo-reglas-v99-silicio.py --json",
        "ronda": 99,
        "fase": 16,
        "ticket": "T140",
        "generaciones": 0,
        "reglas": ["R184", "R185", "R186", "R187", "R188"],
        "cuantas_muerden": len(muerden),
        "de_cuantas": len(pruebas),
        "todas_muerden": len(muerden) == len(pruebas),
        "el_sha_prueba_la_restauracion": (
            "se guardan los bytes, se rompe el fichero, se restaura y se exige el mismo sha256. "
            "Sin ese paso la prueba seria teatro"
        ),
        "pruebas": [p.a_json() for p in pruebas],
        "veredicto": (
            f"{len(muerden)} de {len(pruebas)} muerden"
            if len(muerden) == len(pruebas)
            else f"solo {len(muerden)} de {len(pruebas)} muerden: las demas no comprueban nada"
        ),
    }
    if args.json:
        SALIDA.write_text(
            json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  escrito {SALIDA.relative_to(RAIZ)}")
    return 0 if len(muerden) == len(pruebas) else 1


if __name__ == "__main__":
    sys.exit(main())
