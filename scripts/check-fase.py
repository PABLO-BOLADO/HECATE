#!/usr/bin/env python3
"""Comprueba que cada ticket de una fase tiene su artefacto en la ruta pedida (R127 punto 4).

# Por que existe

R127 cambia el push de "uno por ticket" a "uno por fase". El coste de esa cadencia es que un ticket
puede declararse cerrado sin artefacto y nadie se entera hasta que alguien lo busca semanas despues.
Este script es lo que hace que el push de la fase no suba trabajo declarado y no hecho.

# Que comprueba

Lee el acta de la fase (`docs/operations/fase-N-closures-v88.md`), extrae la tabla
`ticket | estado | artefacto | ...` y, para cada fila `cerrado`, comprueba que el artefacto existe.

| estado | que exige |
| --- | --- |
| `cerrado` | el fichero de la columna `artefacto` **existe** |
| `falsado` | la fila cita una medicion; el artefacto puede estar dentro de un `.md` |
| `propuesta_con_ADR` | el ADR citado existe |

# Lo que NO hace

No juzga si el artefacto es *bueno*: eso es la puerta. Solo comprueba que **existe**, que es la
diferencia entre "hecho" y "declarado".

Uso:
    python scripts/check-fase.py 0
    python scripts/check-fase.py 1 --json
"""

from __future__ import annotations

import json
import posixpath
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

#: Estados que R51 admite. Cualquier otro en la tabla es un ticket sin cerrar.
ESTADOS = {"cerrado", "falsado", "propuesta_con_adr"}

#: `docs/operations/fase-N-closures-vNN.md` -> el acta de la fase. Se prueban de la ronda mas nueva
#: a la mas vieja: una ronda nueva no puede romper la comprobacion de las anteriores, y una fase que
#: existe en dos rondas se lee de la ultima, que es la vigente.
#: Plantillas de nombre del acta, **de la ronda mas nueva a la mas vieja**. La ronda nueva se anade
#: a la cabeza o el script no la encuentra y se niega a validar la fase: paso en la ronda 90, donde
#: esta tupla seguia diciendo `(89, 88)` y el acta `-v90` existia sin que nadie la mirara.
#: Las rondas historicas, como suelo. Desde la ronda 95 la cabeza **se deriva** del disco, por el
#: mismo motivo por el que el cuarto numero de la puerta se deriva desde la ronda 90: una cifra
#: escrita a mano al lado de la que manda se queda atras justo cuando no se nota. Al abrir la 95
#: este script seguia diciendo `v94` y contestaba «fase 0: 6 tickets» cuando la 95 tiene 8.
_HISTORICAS = (94, 93, 92, 91, 90, 89, 88)


def _ronda_derivada() -> int | None:
    """La ronda de `examples/ronda-vigente.json`, o `None` (R211.4).

    R211 obliga a que **la misma lectura** gobierne `check-fase.py` y la formula. Se prefiere este
    fichero, y solo se acepta si tiene libro de obra: una ronda derivada sin libro no es una ronda
    que este script pueda vigilar.
    """
    ruta = RAIZ / "examples" / "ronda-vigente.json"
    if not ruta.is_file():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    ronda = datos.get("ronda")
    return int(ronda) if isinstance(ronda, int) else None


def _rondas_publicadas() -> tuple[int, ...]:
    """Las rondas con libro de obra en disco, de la mas nueva a la mas vieja.

    La derivada de `examples/ronda-vigente.json` va **a la cabeza** cuando tiene libro: es la que
    R211 declara vigente y la que el operador espera que este script valide.
    """
    publicadas = sorted(
        (
            int(p.parent.name[1:])
            for p in (RAIZ / "rounds").glob("v*/ledger.json")
            if p.parent.name[1:].isdigit()
        ),
        reverse=True,
    )
    derivada = _ronda_derivada()
    if derivada is not None and derivada in publicadas:
        publicadas = [derivada, *(r for r in publicadas if r != derivada)]
    return tuple(publicadas) or _HISTORICAS


#: Plantillas del acta, de la ronda mas nueva a la mas vieja.
ACTAS = tuple(f"docs/operations/fase-{{n}}-closures-v{v}.md" for v in _rondas_publicadas())

#: La ronda que este script vigila: **la mas nueva con libro de obra**, derivada del disco.
RONDA_VIGENTE = f"v{_rondas_publicadas()[0]}"


def _plano(texto: str) -> str:
    """Minusculas y sin acentos, para comparar estados escritos a mano."""
    reemplazos = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return " ".join(texto.translate(reemplazos).lower().split())


def leer_acta(ruta: Path) -> list[dict[str, str]]:
    """Extrae las filas de la tabla de tickets del acta.

    Se buscan las lineas que empiezan por `| **T` (el ticket en negrita) y se parten por `|`. Es la
    forma que el acta usa; una tabla sin tickets devuelve lista vacia y el script lo dice.
    """
    filas: list[dict[str, str]] = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        limpia = linea.strip()
        if not limpia.startswith("| **T"):
            continue
        celdas = [c.strip() for c in limpia.strip("|").split("|")]
        if len(celdas) < 3:
            continue
        ticket = re.sub(r"[*`]", "", celdas[0]).strip()
        estado = _plano(re.sub(r"[*`]", "", celdas[1]))
        artefacto = re.sub(r"[*`]", "", celdas[2]).strip()
        filas.append({"ticket": ticket, "estado": estado, "artefacto": artefacto})
    return filas


def _candidatos(campo: str, acta: Path) -> list[list[str]]:
    """Extrae las rutas de un campo que puede llevar markdown y varias separadas por `+` o comas.

    Devuelve, por cada artefacto citado, la **lista de sitios donde puede estar**. Una sola ruta no
    vale: el acta escribe `[`prompt88-baseline.md`](prompt88-baseline.md)` --relativa a
    `docs/operations/`-- pero tambien `check-rules.py + verify.sh`, que viven en `scripts/`. La
    primera version probaba solo contra la raiz del repositorio, asi que **el acta de la fase 0,
    entera en verde, salia en rojo con los 8 tickets**: el defecto no estaba en los tickets, estaba
    en el resolvedor. Un comprobador que se equivoca siempre en la misma direccion no comprueba.

    Se admiten varias ubicaciones conocidas y no una busqueda libre por el arbol: un `verify.sh`
    encontrado en `target/` no es el `verify.sh` del proyecto.
    """
    # `as_posix()` y no `str()`: en Windows `relative_to` devuelve `docs\operations`, y
    # `posixpath.normpath` no parte por la barra invertida, asi que la tomaba por un unico
    # componente y `docs\operations/../adr/x.md` colapsaba a `adr/x.md` -- que no existe. Es el
    # tercer defecto del mismo resolvedor; los tres daban rojo falso.
    relativo = acta.parent.relative_to(RAIZ).as_posix()
    candidatos: list[list[str]] = []
    for bruto in re.split(r"[+,]", campo):
        trozo = bruto.strip()
        enlace = re.search(r"\]\(([^)]+)\)", trozo)
        if enlace:
            destino = enlace.group(1)
            if destino.startswith("../"):
                # `../adr/0153-x.md` desde `docs/operations/` -> `docs/adr/0153-x.md`.
                # Con `posixpath.normpath` y no con un `.replace("/../", "/")`: el reemplazo
                # dejaba `docs/operations/adr/...`, que no existe, y la fase entera salia en rojo
                # por un defecto del resolvedor otra vez.
                candidatos.append([posixpath.normpath(posixpath.join(relativo, destino))])
            elif "/" in destino:
                candidatos.append([destino.lstrip("./")])
            else:
                candidatos.append(
                    [f"{relativo}/{destino}", f"scripts/{destino}", destino],
                )
        elif "/" in trozo:
            candidatos.append([trozo.lstrip("./")])
        elif trozo.endswith((".md", ".py", ".sh", ".json", ".rs", ".toml")):
            candidatos.append(
                [
                    f"{relativo}/{trozo}",
                    f"scripts/{trozo}",
                    f"docs/adr/{trozo}",
                    f"examples/{trozo}",
                    trozo,
                ],
            )
    return candidatos


def _existe(candidatos: list[str]) -> str | None:
    """Devuelve la primera ruta que existe, o `None` si no existe ninguna."""
    for ruta in candidatos:
        normal = Path(ruta)
        if (RAIZ / normal).is_file():
            return normal.as_posix()
    return None


def _comprobar_fila(
    fila: dict[str, str], acta: Path
) -> tuple[str | None, dict[str, object] | None]:
    """Comprueba un ticket. Devuelve `(problema, verificacion)`; los dos son excluyentes.

    Se saca de `main` porque la comprobacion tiene cuatro desenlaces --estado invalido, sin
    artefacto, artefacto que falta, artefacto encontrado-- y dejarlos en linea empujaba a `main`
    por encima del limite de ramas de ruff. El limite no es un capricho: cuando `main` pasa de doce
    ramas, la que se olvida es siempre la que devuelve rojo.
    """
    estado = fila["estado"]
    if estado not in ESTADOS:
        return f"{fila['ticket']}: estado «{estado}» no es de R51 ({sorted(ESTADOS)})", None

    candidatos = _candidatos(fila["artefacto"], acta)
    if not candidatos:
        return f"{fila['ticket']}: no cita ningun artefacto", None

    # Se informa de la ruta **encontrada**, no de la candidata: si el acta dice
    # `prompt88-baseline.md` y esta en `docs/operations/`, el mensaje verde tiene que decir
    # `docs/operations/prompt88-baseline.md` o el operador no sabe que se comprobo.
    resueltas: list[str] = []
    faltan: list[str] = []
    for grupo in candidatos:
        encontrada = _existe(grupo)
        if encontrada is None:
            faltan.append(grupo[0])
        else:
            resueltas.append(encontrada)

    if faltan and estado == "cerrado":
        return f"{fila['ticket']}: cerrado pero faltan {faltan}", None
    if faltan:
        # Un falsado o una propuesta pueden citar algo que aun no existe (el ADR se escribe
        # despues); se informa pero no es rojo.
        return f"{fila['ticket']}: {estado} cita {faltan}, que no existe (aviso)", None
    return None, {"ticket": fila["ticket"], "rutas": resueltas}


def _acta_de(fase: str) -> tuple[Path | None, str]:
    """El acta de la fase y, si no vale, el motivo. Extraido de `main` para no sumar ramas alli.

    Devuelve `(acta, "")` cuando el acta existe **y es de la ronda vigente**, y `(None, motivo)` en
    cualquier otro caso.
    """
    acta = next(
        (
            RAIZ / plantilla.format(n=fase)
            for plantilla in ACTAS
            if (RAIZ / plantilla.format(n=fase)).is_file()
        ),
        None,
    )
    if acta is None:
        buscadas = ", ".join(p.format(n=fase) for p in ACTAS)
        return None, f"FALTA un acta para la fase {fase}: sin acta no hay nada ({buscadas})"
    # **El acta tiene que ser de la ronda vigente.** La busqueda cae a la ronda anterior por
    # comodidad (para no romper las fases ya cerradas), y eso dejo pasar un verde falso en la
    # ronda 89: la fase 5 no tenia acta `-v89` propia, el script encontro la `-v88`, y las filas
    # `T51-T60` de la ronda 88 **casualmente existen tambien como tickets** de la ronda 89 en otras
    # fases. El resultado fue «fase 5: 10 tickets, cada ticket tiene su artefacto» sobre el acta de
    # otra ronda. Un comprobador que acepta el libro de otro ano no comprueba este.
    #
    # Se detecta por el nombre del fichero, que lleva la ronda, y no se adivina por el contenido:
    # dos actas distintas pueden tener contenido identico y entonces nada lo delataria.
    if RONDA_VIGENTE not in acta.name:
        buscadas = ", ".join(p.format(n=fase) for p in ACTAS)
        return None, (
            f"FALTA el acta de la ronda {RONDA_VIGENTE} para la fase {fase}. "
            f"La que hay es de otra ronda ({acta.name}) y **no vale**: sus tickets son de otro "
            f"libro de obra. Buscadas: {buscadas}"
        )
    return acta, ""


def main() -> int:
    """Comprueba la fase indicada y sale con 1 si un ticket cerrado no tiene su artefacto."""
    # La salida lleva simbolos como `·` y `κ`, y un ticket puede citarlos. En una consola Windows
    # con cp1252, `print` de esos caracteres lanza `UnicodeEncodeError` y el script muere **antes**
    # de decir que ticket falla -- el defecto del instrumento otra vez: un comprobador que se cae
    # cuando el contenido tiene acentos no comprueba nada en este repositorio.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argumentos = sys.argv[1:]
    como_json = "--json" in argumentos
    numeros = [a for a in argumentos if a.isdigit()]
    if not numeros:
        print("uso: python scripts/check-fase.py <fase>   (por ejemplo: 0, 1, 2)")
        return 2
    fase = numeros[0]
    acta, motivo = _acta_de(fase)
    if acta is None:
        print(motivo)
        return 1

    filas = leer_acta(acta)
    if not filas:
        print(f"{acta.name}: no encuentro filas `| **T...` con su tabla")
        return 1

    problemas: list[str] = []
    verificados: list[dict[str, object]] = []
    resumen: dict[str, int] = {}
    for fila in filas:
        resumen[fila["estado"]] = resumen.get(fila["estado"], 0) + 1
        problema, verificado = _comprobar_fila(fila, acta)
        if problema is not None:
            problemas.append(problema)
        if verificado is not None:
            verificados.append(verificado)

    duros = [p for p in problemas if "(aviso)" not in p]
    if como_json:
        print(
            json.dumps(
                {
                    "fase": fase,
                    "tickets": len(filas),
                    "resumen": resumen,
                    "verificados": verificados,
                    "problemas": problemas,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"fase {fase}: {len(filas)} tickets · {resumen}")
        for verificado in verificados:
            print(f"  ok {verificado['ticket']}: {', '.join(verificado['rutas'])}")
        for problema in problemas:
            print(f"  {'x' if '(aviso)' not in problema else '-'} {problema}")

    if duros:
        print(f"\n{len(duros)} ticket(s) no cumplen: la fase no se empuja (R127)")
        return 1
    print("\ncada ticket de la fase tiene su artefacto en la ruta pedida")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
