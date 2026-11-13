"""Cuenta las comprobaciones de reglas del registro y **detecta banderas duplicadas**.

# El defecto que este script existe para cazar

En la ronda 94, la regla nueva (R159) nacio con la bandera `--solo-fuente-vigente`, que **ya era**
la de R136. El registro tiene forma de diccionario `{bandera: (comprobaciones, cabecera)}`, y un
diccionario **se queda con la ultima**: la regla nueva se guardo encima de la vieja, `verify.sh`
anadio su paso, el total de pasos subio de 139 a 140... y **el numero de reglas ejecutadas no
subio**. El paso decia «regla 159 en verde» ejecutando la comprobacion de la 136.

Nadie lo vio porque el unico numero que se miraba era el de pasos. El recuento de comprobaciones de
reglas es el que lo delata, y este script lo imprime y lo compara con el numero de banderas: **si
los dos numeros no coinciden, hay una colision**.

# Como se usa

    .venv/Scripts/python.exe scripts/cuenta-reglas.py            # el recuento
    .venv/Scripts/python.exe scripts/cuenta-reglas.py --json     # para la puerta

Sale con codigo 1 si encuentra una bandera duplicada en `check-rules.py` o un `regla_con_hueco`
duplicado en `verify.sh`. Un duplicado en el segundo es menos grave pero tambien miente: el paso se
anuncia dos veces y solo ejecuta una comprobacion.

# Lo que NO cuenta

Las reglas que solo viven en prosa no aparecen aqui: no tienen comprobacion que contar. La lista,
con su recuento y su clasificacion, vive en `docs/operations/reglas-p95.md` §1 **y no en este
fichero**: una enumeracion dentro de un script es una mencion, y una mencion no es un control. La
primera version de este docstring enumeraba esas reglas y el detector de
`inventaria-reglas-v95.py` las conto como ejecutadas por estar citadas aqui.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CHECK = RAIZ / "scripts" / "check-rules.py"
VERIFY = RAIZ / "scripts" / "verify.sh"


def asignaciones(arbol: ast.Module) -> list[tuple[str, ast.expr]]:
    """`(nombre, valor)` de cada asignacion con nombre del modulo, con o sin anotacion.

    # La trampa que esto evita

    La primera version solo miraba `ast.Assign`. El diccionario de banderas del registro esta
    **anotado** (`solos: dict[...] = {`), que en el arbol es un `ast.AnnAssign`: el script no
    encontraba ninguna bandera, ponia `comprobaciones: 0` y luego imprimia las 110 como «sin
    constante legible». Un cero que parece un dato.
    """
    salida: list[tuple[str, ast.expr]] = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Assign) and len(nodo.targets) == 1:
            objetivo = nodo.targets[0]
            if isinstance(objetivo, ast.Name):
                salida.append((objetivo.id, nodo.value))
        elif isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            salida.append((nodo.target.id, nodo.value))
    return [(nombre, valor) for nombre, valor in salida if valor is not None]


def banderas_del_registro() -> list[str]:
    """Las claves `--solo-*` del diccionario `solos`, en orden de aparicion."""
    texto = CHECK.read_text(encoding="utf-8")
    inicio = texto.find("solos = {")
    if inicio < 0:
        raise SystemExit("no encuentro el diccionario `solos` en check-rules.py")
    return re.findall(r'"(--solo-[a-z0-9-]+)":', texto[inicio:])


def comprobaciones_por_bandera() -> dict[str, int]:
    """Cuantas comprobaciones lleva cada bandera, contadas con `ast` y no con regex.

    # Por que `ast` y no una expresion regular

    La primera version de este script buscaba `^\\s*\\("` dentro del texto de la constante. Falla
    en las constantes escritas **en una sola linea** —`COMPROBACIONES_CIERRE = (("regla 51 ...",
    f),)`— porque no hay ninguna linea que empiece por `("`, y el corte `^)` se va a la constante
    siguiente: el recuento salia al doble (220 donde hay 110). Un contador que se equivoca por dos
    es peor que no tener contador, porque el numero parece razonable. `ast` cuenta elementos de una
    tupla, que es lo que son.
    """
    arbol = ast.parse(CHECK.read_text(encoding="utf-8"))
    definidas: dict[str, int] = {}
    for nombre, valor in asignaciones(arbol):
        if isinstance(valor, (ast.Tuple, ast.List)):
            definidas[nombre] = len(valor.elts)

    salida: dict[str, int] = {}
    for nombre, valor in asignaciones(arbol):
        if nombre != "solos" or not isinstance(valor, ast.Dict):
            continue
        for clave, definicion in zip(valor.keys, valor.values, strict=False):
            bandera = clave.value if isinstance(clave, ast.Constant) else ""
            if isinstance(definicion, ast.Tuple) and definicion.elts:
                constante = definicion.elts[0]
                nombre_constante = constante.id if isinstance(constante, ast.Name) else ""
                salida[bandera] = definidas.get(nombre_constante, -1)
            else:
                salida[bandera] = -1
    return salida


def banderas_de_la_puerta() -> list[str]:
    """Los `regla_con_hueco <bandera>` de `verify.sh`, en orden."""
    return re.findall(r"regla_con_hueco\s+([a-z0-9-]+)", VERIFY.read_text(encoding="utf-8"))


def duplicados(secuencia: list[str]) -> list[str]:
    """Los elementos que aparecen mas de una vez, sin repetir en la salida."""
    vistos: set[str] = set()
    repetidos: list[str] = []
    for elemento in secuencia:
        if elemento in vistos and elemento not in repetidos:
            repetidos.append(elemento)
        vistos.add(elemento)
    return repetidos


def main() -> int:
    banderas = banderas_del_registro()
    por_bandera = comprobaciones_por_bandera()
    puerta = banderas_de_la_puerta()

    dup_registro = duplicados(banderas)
    dup_puerta = duplicados(puerta)
    total = sum(por_bandera.values())

    if "--json" in sys.argv[1:]:
        print(
            json.dumps(
                {
                    "banderas": len(banderas),
                    "comprobaciones": total,
                    "en_la_puerta": len(puerta),
                    "duplicadas_en_el_registro": dup_registro,
                    "duplicadas_en_la_puerta": dup_puerta,
                },
                ensure_ascii=False,
                indent=1,
            )
        )
        return 1 if (dup_registro or dup_puerta) else 0

    print(f"banderas --solo-* en el registro : {len(banderas)}")
    print(f"comprobaciones que ejecutan      : {total}")
    print(f"regla_con_hueco en verify.sh     : {len(puerta)}")
    if "--detalle" in sys.argv[1:]:
        for bandera, cuantas in por_bandera.items():
            print(f"  {bandera:38s} {cuantas}")
    if len(banderas) != len(por_bandera):
        faltan = sorted(set(banderas) - set(por_bandera))
        cuantas = len(banderas) - len(por_bandera)
        print(f"  aviso: {cuantas} bandera(s) sin constante legible: {faltan}")
    if dup_registro:
        print(f"  EN ROJO: banderas duplicadas en el registro: {dup_registro}")
    if dup_puerta:
        print(f"  EN ROJO: regla_con_hueco duplicado en verify.sh: {dup_puerta}")
    if dup_registro or dup_puerta:
        print()
        print("Un duplicado hace que la regla nueva NO se ejecute y que el recuento no suba.")
        return 1
    print()
    print("sin colisiones: cada bandera ejecuta su propia comprobacion")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
