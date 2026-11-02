"""Los `.ps1` de `scripts/` tienen que poder ejecutarse en Windows.

# El defecto que este test impide

`scripts/test-swarm.ps1` arranca **dos nodos reales**, los conecta por una semilla y comprueba
que el ingress enruta a expertos locales y remotos. Es la vía B del proyecto entera: dos
procesos, un tejido, un reenvío.

Y **no se podía ejecutar**. PowerShell 5.1 lee un `.ps1` sin BOM con la página de códigos del
sistema —cp1252 en esta máquina— y un `—` (U+2014) escrito en UTF-8 llega como tres bytes
sueltos que rompen la cadena en la que viven. El parser falla con `Falta la cadena en el
terminador`, que no dice nada sobre el carácter culpable ni sobre la línea, y el script entero
deja de existir.

Llevaba así desde que se escribió, y **nadie se enteró** porque no estaba en la puerta. Un
script que nunca se ejecuta no se rompe: se queda roto.

# Por qué este test y no un paso más en `verify.sh`

Un paso de PowerShell dentro de `verify.sh` (bash) es frágil y no añade cobertura: lo que hace
falta es que el fichero sea **ejecutable**, no que se ejecute en cada verificación. Un `.ps1`
que parsea es una condición que se puede comprobar sin arrancar nada, en cualquier plataforma,
en milisegundos.

# Lo que comprueba, y lo que no

Comprueba que **todo carácter del fichero se puede escribir en cp1252**, que es la condición
necesaria para que PowerShell 5.1 lo lea sin BOM. No comprueba la sintaxis: un `.ps1` con
acentos válidos y un paréntesis de más sigue fallando, y para eso está ejecutarlo.

La alternativa —guardar los `.ps1` con BOM UTF-8— también funciona y es más permisiva. No se usa
porque el proyecto ya decidió, en los documentos del prompt 66, que **lo que el terminal no
puede imprimir no se escribe**: la misma regla para los `.md` y para los `.ps1` evita dos listas
de excepciones.
"""

from __future__ import annotations

from pathlib import Path

import pytest

# `tests/python/x.py` -> `tests/` -> la raiz del repositorio.
RAIZ = Path(__file__).resolve().parent.parent.parent
SCRIPTS = RAIZ / "scripts"

# Los caracteres que cp1252 no puede representar. Se listan por nombre en el mensaje de error,
# porque
# «U+2014» no le dice nada a quien lo lee y «em dash» sí.
NOMBRES = {
    "\u2014": "em dash",
    "\u2013": "en dash",
    "\u2018": "comilla simple izquierda",
    "\u2019": "comilla simple derecha",
    "\u201c": "comilla doble izquierda",
    "\u201d": "comilla doble derecha",
    "\u2026": "puntos suspensivos",
    "\u2192": "flecha derecha",
    "\u2212": "signo menos",
    "\u03bb": "lambda",
    "\u03c3": "sigma",
    "\u2264": "menor o igual",
    "\u2265": "mayor o igual",
    "\u2260": "distinto",
}


def scripts_de_powershell() -> list[Path]:
    """Los `.ps1` del repositorio, en orden estable para que el fallo sea reproducible."""
    return sorted(SCRIPTS.glob("*.ps1"))


# Los bytes de cp1252 que PowerShell acepta como delimitador de cadena. No son solo los ASCII:
# PowerShell admite **comillas tipograficas** como cierre de cadena, y en cp1252 esas comillas
# ocupan 0x91..0x94. Un caracter UTF-8 cuyo ultimo byte caiga aqui cierra la cadena en la que vive
# y el parser muere sin decir cual es el culpable.
#
#   0x22 `"`   0x27 `'`   0x60 backtick     -- los ASCII
#   0x91 arquetipo  0x92 arquetipo  0x93 arquetipo  0x94 arquetipo   -- cp1252 los mapea a comillas
#
# Ojo con el byte que se mira: es el de la **codificacion UTF-8**, no el valor del caracter en
# cp1252. El guion medio (U+2013) vale 0x96 en cp1252 y sus bytes UTF-8 son E2 80 **93**, asi que
# rompe; la comilla de apertura (U+201C) vale 0x93 en cp1252 y sus bytes son E2 80 **9C**, y no
# rompe. Confundir los dos es el error que este comentario existe para no repetir.
DELIMITADORES = frozenset({0x22, 0x27, 0x60, 0x91, 0x92, 0x93, 0x94})


def rompe_el_parser(caracter: str) -> bool:
    """Dice si `caracter` rompe un `.ps1` leido como cp1252.

    El defecto no es «el caracter no existe en cp1252» -- `--` (U+2014) **si** existe, es el byte
    0x97. El defecto es que sus **tres bytes UTF-8** (E2 80 94) se leen como tres caracteres
    cp1252 (E2='a', 80='EUR', 94='"'), y el ultimo es una **comilla de cierre**. La cadena termina
    ahi y el resto del fichero se parsea como codigo.

    Por eso un acento no rompe nada -- 'o' son C3 B3, y 0xB3 es '3' en cp1252 -- y un guion largo
    si. La condicion se calcula, no se tabula: una tabla se queda corta con el siguiente caracter
    raro que alguien pegue.
    """
    if ord(caracter) <= 127:
        return False
    return any(byte in DELIMITADORES for byte in caracter.encode("utf-8"))


def test_hay_scripts_de_powershell() -> None:
    """El glob no puede devolver vacio: un test que no mira nada pasa siempre.

    Sin esto, renombrar `scripts/` o mover los `.ps1` convertiria este fichero en un verde
    permanente que no comprueba nada -- el defecto que la regla 1 prohibe.
    """
    encontrados = scripts_de_powershell()
    assert encontrados, (
        f"no hay ningun .ps1 en {SCRIPTS}: si se han movido, este test tiene que apuntar al sitio "
        "nuevo o borrarse, pero no quedarse mirando un directorio vacio"
    )


def test_la_deteccion_caza_el_defecto_que_la_motivo() -> None:
    """Control del propio detector, con los caracteres reales del incidente.

    Un detector que nunca ha dicho que si no se ha probado. Se comprueba con el caracter que rompio
    `test-swarm.ps1` (U+2014) y con dos que **no** rompen (un acento y un guion medio), para que el
    test falle tanto si el detector deja de detectar como si empieza a detectar de mas.
    """
    assert rompe_el_parser(chr(0x2014)), "el em dash es el caracter que rompio el script"
    assert rompe_el_parser(chr(0x2192)), "la flecha derecha acaba en el mismo byte que el em dash"
    assert rompe_el_parser(chr(0x2212)), "el signo menos tambien"
    # La comilla tipografica de APERTURA no rompe: su tercer byte UTF-8 es 0x9C, que en cp1252
    # es una o ligada. La de CIERRE del em dash si, porque su tercer byte es 0x94. Es el mismo
    # byte leido de dos maneras, y por eso la condicion se calcula sobre los bytes y no sobre
    # el caracter.
    assert not rompe_el_parser(chr(0x201C)), "0x9C en cp1252 es una o ligada, no una comilla"
    assert not rompe_el_parser(chr(0x00F3)), "una o acentuada no cierra ninguna cadena"
    assert rompe_el_parser(chr(0x2013)), "el guion medio acaba en 0x93, que si delimita"
    assert not rompe_el_parser("a"), "el ASCII nunca es el problema"


@pytest.mark.parametrize("script", scripts_de_powershell(), ids=lambda ruta: ruta.name)
def test_un_script_de_powershell_se_puede_leer_sin_bom(script: Path) -> None:
    """Ningun `.ps1` puede contener un caracter que cierre una cadena al leerse como cp1252.

    PowerShell 5.1 en Windows lee un `.ps1` sin BOM con la pagina de codigos del sistema. Un
    caracter cuyo UTF-8 acabe en comilla rompe el fichero entero, y el mensaje del parser
    (`Falta la cadena en el terminador`) no dice ni el caracter ni la linea.

    El arreglo es sustituirlo por su equivalente ASCII (`-` por el guion largo, `->` por la
    flecha), no anadir un BOM: el proyecto ya escribe los documentos con esa regla y dos listas de
    excepciones acaban discrepando.
    """
    texto = script.read_text(encoding="utf-8")
    culpables: list[str] = []
    for numero, linea in enumerate(texto.splitlines(), start=1):
        for caracter in linea:
            if rompe_el_parser(caracter):
                nombre = NOMBRES.get(caracter, f"U+{ord(caracter):04X}")
                culpables.append(f"  linea {numero}: {nombre} ({caracter!r})")

    assert not culpables, (
        f"{script.name} contiene caracteres que cierran una cadena al leerse como cp1252, y el "
        "script fallaria al parsear con un mensaje que no dice cual es:\n"
        + "\n".join(culpables)
        + "\nSustituyelos por su equivalente ASCII (`-`, `->`, ...). Un .ps1 que no parsea no se "
        "ejecuta, y un script que no se ejecuta no se rompe: se queda roto."
    )
