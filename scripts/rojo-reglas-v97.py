"""Demuestra el rojo de R174 rompiendo el artefacto y restaurandolo (R1, leccion ronda 87).

Un check que no se ha visto fallar no es un check. Este script escribe cada rojo, comprueba que la
puerta lo caza, y deja el fichero **byte a byte** como estaba.

    .venv/Scripts/python.exe scripts/rojo-reglas-v97.py
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from collections.abc import Callable

RAIZ = pathlib.Path(__file__).resolve().parents[1]
PY = sys.executable
RUTAS = RAIZ / "docs" / "operations" / "rutas-v97.md"
PRESERVACION = RAIZ / "examples" / "preservacion-v97.json"
POOL = RAIZ / "examples" / "pool-v97.json"


def _vigente(patron: str) -> pathlib.Path:
    """El artefacto de la ronda **mas alta** que existe, no el de la ronda en que se escribio esto.

    El defecto que esto cierra: `check-rules.py` lee el documento de la ronda vigente
    (`dos-condiciones-v98.json` desde la 98), y este demostrador seguia rompiendo el `v97`. Mutar un
    fichero que la regla ya no abre es una demostracion **vacia**: habria dado rojo sin que la
    regla mirase. Resolviendolo por glob no vuelve a quedarse atras nunca.
    """
    candidatos = []
    for ruta in RAIZ.glob(f"examples/{patron}"):
        sufijo = ruta.stem.rsplit("-v", 1)[-1]
        if sufijo.isdigit():
            candidatos.append((int(sufijo), ruta))
    if not candidatos:
        raise SystemExit(f"no hay ningun `examples/{patron}` que romper")
    return max(candidatos)[1]


CONDICIONES = _vigente("dos-condiciones-v*.json")
TRADUCCION = _vigente("traduccion-v*.json")
#: El artefacto de los cuatro ejes. La regla R126 lee el de la ronda vigente, asi que aqui se rompe
#: ese: tocar el `v88` no probaria nada de lo que la puerta lee hoy.
EJES = _vigente("resolucion-ejes-v*.json")


def _traducido_del_artefacto() -> pathlib.Path:
    """El primer documento que el artefacto **vigente** declara traducido.

    Estaba escrito a mano (`docs/adr/0217-el-margen-en-estado.md`) y la ronda 98 tradujo `0141`:
    el demostrador seguia escribiendo prosa en un documento que el artefacto ya no nombraba, la
    regla no lo abria y los dos rojos de prosa decian «verde» sobre un fichero intocable. Leyendolo
    del artefacto, el rojo apunta siempre a lo que la regla va a leer.
    """
    datos = json.loads(TRADUCCION.read_text(encoding="utf-8"))
    for lote in datos.get("lotes") or []:
        for nombre in lote.get("traducidos") or []:
            return RAIZ / nombre
    raise SystemExit(f"`{TRADUCCION.name}` no declara ningun documento traducido que romper")


TRADUCIDO = _traducido_del_artefacto()


def corre(bandera: str) -> tuple[int, str]:
    """Lanza la comprobacion sola y devuelve su codigo y las dos ultimas lineas utiles."""
    proceso = subprocess.run(
        [PY, str(RAIZ / "scripts" / "check-rules.py"), bandera],
        capture_output=True,
        text=True,
        cwd=str(RAIZ),
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    lineas = [ln for ln in (proceso.stdout + proceso.stderr).splitlines() if ln.strip()]
    return proceso.returncode, " | ".join(lineas[-2:])[:220]


def rojo_de_ruta(etiqueta: str, mutar: Callable[[str], str]) -> bool:
    """Aplica `mutar` al documento de rutas, comprueba el rojo y restaura.

    La restauracion va en un `finally` y en bytes: con `newline=""` una restauracion que devuelve
    CRLF deja el fichero «modificado» sin que cambie un solo caracter, y el commit siguiente mete
    ruido en el diff (ADR 0031: el fin de linea no es contenido).
    """
    original = RUTAS.read_bytes()
    texto = original.decode("utf-8")
    mutado = mutar(texto)
    if mutado == texto:
        print(f"  x {etiqueta}: la mutacion no cambio nada; el rojo seria mentira")
        return False
    try:
        RUTAS.write_bytes(mutado.encode("utf-8"))
        codigo, cola = corre("--solo-ruta-con-fecha")
    finally:
        RUTAS.write_bytes(original)
    restaurado = RUTAS.read_bytes() == original
    if codigo == 0:
        print(f"  x {etiqueta}: la puerta siguio en VERDE con el defecto puesto")
        return False
    if not restaurado:
        print(f"  x {etiqueta}: el fichero no se restauro byte a byte")
        return False
    print(f"  ok {etiqueta}: rojo (rc={codigo}) y restaurado")
    print(f"     {cola}")
    return True


def _sin_fecha(texto: str) -> str:
    """Una ruta con `fecha` vacia: es el defecto que R174.1 cierra."""
    return texto.replace("| **round 97** | the route closes", "|  | the route closes", 1)


def _tres_rutas(texto: str) -> str:
    """Borrar la ruta D: la tabla queda con tres y el minor nombra cuatro."""
    lineas = [ln for ln in texto.splitlines() if not ln.startswith("| **D · the hardware**")]
    return "\n".join(lineas) + "\n"


def _criterio_rebajado(texto: str) -> str:
    """Bajar el criterio de la ronda de 18 a 17: el umbral movil que R174.3 prohibe."""
    return texto.replace("18 of 22", "17 of 22")


def _ruta_aplazada(texto: str) -> str:
    """Aplazar la ruta A dos rondas: el bucle que R174.3 existe para cerrar."""
    return texto.replace(
        "| **round 97** | the route closes", "| **round 99** | the route closes", 1
    )


def rojo_de_artefacto(
    ruta: pathlib.Path, bandera: str, etiqueta: str, mutar: Callable[[dict], None]
) -> bool:
    """Aplica `mutar` a un artefacto JSON, comprueba que la regla lo caza y restaura.

    La restauracion va en un `finally` y en bytes: una restauracion que devuelve CRLF deja el
    fichero «modificado» sin que cambie un solo caracter (ADR 0031).
    """
    original = ruta.read_bytes()
    datos = json.loads(original)
    mutar(datos)
    ruta.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    try:
        codigo, cola = corre(bandera)
    finally:
        ruta.write_bytes(original)
    correcto = codigo != 0
    print(f"  {'ok' if correcto else 'FALLO'} {etiqueta}: rojo (rc={codigo}) y restaurado")
    if correcto:
        print(f"     {cola}")
    return correcto


def rojo_de_preservacion(etiqueta: str, mutar: Callable[[dict], None]) -> bool:
    """R172: rompe el artefacto de preservacion de aciertos y comprueba el rojo."""
    return rojo_de_artefacto(PRESERVACION, "--solo-composicion-preserva", etiqueta, mutar)


def rojo_de_pool(etiqueta: str, mutar: Callable[[dict], None]) -> bool:
    """R173: rompe el pool y comprueba que la regla ve que no declara lo que es."""
    return rojo_de_artefacto(POOL, "--solo-pool-heterogeneo", etiqueta, mutar)


def rojo_de_condiciones(etiqueta: str, mutar: Callable[[dict], None]) -> bool:
    """R171: rompe las dos condiciones o el techo y comprueba que la regla lo ve."""
    return rojo_de_artefacto(CONDICIONES, "--solo-dos-condiciones", etiqueta, mutar)


def rojo_de_traduccion(etiqueta: str, mutar: Callable[[dict], None]) -> bool:
    """R170: rompe el censo o un lote y comprueba que la regla lo ve."""
    return rojo_de_artefacto(TRADUCCION, "--solo-idioma-ingles", etiqueta, mutar)


def rojo_de_ejes(etiqueta: str, mutar: Callable[[dict], None]) -> bool:
    """R126: rompe el artefacto de los cuatro ejes y comprueba que la regla lo ve.

    Desde la ronda 97 la regla lee el artefacto **de la ronda**, no el `v88`. Sin este rojo la
    comprobacion se creeria lo que el artefacto dice de si mismo, que es el defecto que la ronda 87
    encontro tres veces: un campo publicado y nunca leido.
    """
    return rojo_de_artefacto(EJES, "--solo-resolucion-eje", etiqueta, mutar)


def rojo_de_prosa(etiqueta: str, anadir: str) -> bool:
    """R170: mete una frase en un documento declarado traducido y comprueba que la regla lo ve.

    Es el unico rojo de la ronda que **no** rompe un JSON: rompe el documento. Una regla que solo
    mira el artefacto se cree lo que el artefacto dice de si mismo, y eso es exactamente lo que R170
    prohibe; este rojo demuestra que la regla abre el fichero.
    """
    original = TRADUCIDO.read_bytes()
    try:
        TRADUCIDO.write_bytes(original + anadir.encode("utf-8"))
        codigo, cola = corre("--solo-idioma-ingles")
    finally:
        TRADUCIDO.write_bytes(original)
    if codigo == 0:
        print(f"  x {etiqueta}: la puerta siguio en VERDE con la prosa puesta")
        return False
    if TRADUCIDO.read_bytes() != original:
        print(f"  x {etiqueta}: el documento no se restauro byte a byte")
        return False
    print(f"  ok {etiqueta}: rojo (rc={codigo}) y restaurado")
    print(f"     {cola}")
    return True


def _cablear_sin_explicar(datos: dict) -> None:
    """Cablear una estrategia que no preserva, sin decir por que: R172.2."""
    for fila in datos["estrategias"]:
        if fila["estrategia"] == "union_corroborada":
            fila["cableada"] = True
            fila["por_que_no_se_cablea"] = ""


def _regresiva_cableada(datos: dict) -> None:
    """Cablear una estrategia que destruye mas de lo que crea y no marcarla: R172.3."""
    for fila in datos["estrategias"]:
        if fila["estrategia"] == "union_corroborada":
            fila["cableada"] = True
            fila["por_que_no_se_cablea"] = "se cablea igual"
            fila["veredicto"] = "convierte y preserva"


def _sin_denominador(datos: dict) -> None:
    """Borrar el denominador declarado: el defecto de la ronda 78."""
    datos["denominador_declarado_antes_de_medir"] = ""


def _sin_ablacion(datos: dict) -> None:
    """Quitar la ablacion: sin suelo no hay contra que comparar."""
    datos["estrategias"] = [f for f in datos["estrategias"] if f["estrategia"] != "seleccion"]


def _sin_destruidos(datos: dict) -> None:
    """Quitar `destruidos`: una estrategia que no dice cuanto destruye no ha medido R172."""
    for fila in datos["estrategias"]:
        fila.pop("destruidos", None)


def _dos_cuantizaciones(datos: dict) -> None:
    """Dos filas con el mismo `modelo` y distinta `celula`: la falsificacion exacta de R173.2.

    Se ajusta `modelos_distintos_en_disco` al numero real (6) para que el unico rojo sea el que
    R173.2 existe para cazar: la fila repetida sigue sin declararse en `cuantizaciones_repetidas`.
    """
    for fila in datos["celdas"]:
        if fila["celula"] == "qwen2.5-coder-0.5b":
            fila["modelo"] = "qwen2.5-3b"
    datos["modelos_distintos_en_disco"] = 6


def _modelos_contados_a_mano(datos: dict) -> None:
    """Publicar mas modelos de los que la tabla tiene: la cifra que se escribe y no se cuenta."""
    datos["modelos_distintos_en_disco"] = 9


def _homogeneo_sin_serlo(datos: dict) -> None:
    """Declarar homogeneo un pool de siete modelos (R173.3)."""
    datos["pool_homogeneo"] = True


def _sin_techo(datos: dict) -> None:
    """Quitar el techo del eje: el pool se publica sin decir cuanto puede moverse (R173.4)."""
    datos["techo_del_eje"] = {}


def _celda_sin_modelo(datos: dict) -> None:
    """Una fila sin `modelo`: la tabla deja de decir de que modelo es la celula (R173.1)."""
    datos["celdas"][0].pop("modelo", None)
    datos["modelos_distintos_en_disco"] = 6


def _compra_rebajada(datos: dict) -> None:
    """Bajar la condicion de compra a lo que la compra da: el umbral movil de R171.4."""
    for fila in datos["tabla"]:
        if fila["condicion"] == "compra":
            fila["exige"] = 72.6


def _techo_escrito_a_mano(datos: dict) -> None:
    """Publicar un `delta_puntos` que su propia formula no da (R133: el techo se ejecuta)."""
    datos["techo_del_software"]["delta_puntos"] = 3.5


def _techo_que_paga_mas_que_la_compra(datos: dict) -> None:
    """Invertir el signo de la frase que sostiene la elevacion."""
    datos["techo_del_software"]["y_menos_que_la_compra"] = 1.043


def _sin_quien_decide(datos: dict) -> None:
    """Quitar `quien_decide`: la ronda tomando una decision que es del titular."""
    datos["quien_decide"] = ""


def _sin_el_numero_de_la_compra(datos: dict) -> None:
    """Quitar `el_numero_que_la_compra_daria`: el control se quedaba sin nada que gobernar.

    La ronda 98 publico su tabla sin este bloque y la regla paso: la condicion 5 se evaluaba sobre
    un diccionario vacio y `cruza_el_release` salia falso. Este rojo demuestra el hueco cerrado.
    """
    datos.pop("el_numero_que_la_compra_daria", None)


def _lote_que_cambia_una_cifra(datos: dict) -> None:
    """Un lote que declara menos numeros despues que antes: la traduccion perdio una cifra."""
    datos["lotes"][0]["numeros_despues"] = datos["lotes"][0]["numeros_antes"] - 1


def _lote_sin_multiconjunto(datos: dict) -> None:
    """Un lote que declara los totales iguales pero el multiconjunto distinto."""
    datos["lotes"][0]["multiconjunto_identico"] = False


def _censo_sin_comando(datos: dict) -> None:
    """Un censo sin el comando que lo produce: una cifra que no se puede reproducir."""
    datos["censo"]["comando"] = ""


def _sin_el_contrato(datos: dict) -> None:
    """Quitar el contrato de generacion del inventario de lo intocable."""
    datos["lo_que_no_se_traduce"] = [
        f for f in datos["lo_que_no_se_traduce"] if "instruccion-sistema" not in str(f.get("que"))
    ]


def _sin_resolucion_declarada(datos: dict) -> None:
    """Deja un eje que cuenta sin `resolucion_declarada`: la regla tiene que notar el hueco."""
    for eje in datos.get("ejes") or []:
        if not eje.get("retirada"):
            eje["resolucion_declarada"] = None
            return


def _suma_escrita_a_mano(datos: dict) -> None:
    """Escribe la suma de los pasos a mano y la descuadra de los ejes."""
    pasos = datos.get("pasos_minimos") or {}
    pasos["total"] = round(float(pasos.get("total") or 0.0) + 0.5, 4)


def _capacidad_que_no_es_uno_entre_n(datos: dict) -> None:
    """Publica una resolucion de capacidad que no es `1/n`."""
    for eje in datos.get("ejes") or []:
        if eje.get("eje") == "capacidad":
            eje["resolucion_declarada"] = 0.125
            return


def _eje_retirado_que_cuenta(datos: dict) -> None:
    """Devuelve al calculo un eje retirado sin tocar la suma publicada (R121)."""
    for eje in datos.get("ejes") or []:
        if eje.get("retirada"):
            eje["retirada"] = False
            return


def _etapa(
    titulo: str,
    casos: list[tuple[str, Callable]],
    aplicar: Callable[[str, Callable], bool],
    bandera: str,
) -> bool:
    """Escribe, demuestra y restaura una familia de rojos. Devuelve si todos se cazaron."""
    print(f"\n=== {titulo} ===")
    resultados = [aplicar(etiqueta, mutar) for etiqueta, mutar in casos]
    codigo, cola = corre(bandera)
    print(f"\ntras restaurar: rc={codigo}")
    print(f"  {cola}")
    return codigo == 0 and all(resultados)


def main() -> int:
    """Demuestra los rojos de las seis reglas nuevas y deja el arbol como estaba."""
    # La salida de `check-rules.py` lleva acentos y flechas, y en Windows la consola no siempre es
    # UTF-8: sin esto el demostrador se cae con `UnicodeEncodeError` **despues** de haber mutado un
    # artefacto, y un rojo que tumba por codificacion no demuestra nada.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    etapas = [
        (
            "ROJO DE R174",
            [
                ("ruta sin `fecha`", _sin_fecha),
                ("tres rutas donde el minor nombra cuatro", _tres_rutas),
                ("criterio de la ronda rebajado de 18 a 17", _criterio_rebajado),
                ("ruta A aplazada dos rondas", _ruta_aplazada),
            ],
            rojo_de_ruta,
            "--solo-ruta-con-fecha",
        ),
        (
            "ROJO DE R172",
            [
                ("estrategia cableada con preserva < 1,00", _cablear_sin_explicar),
                ("regresiva cableada sin marcarse `regresiva`", _regresiva_cableada),
                ("artefacto sin el denominador declarado", _sin_denominador),
                ("artefacto sin la ablacion", _sin_ablacion),
                ("estrategia sin `destruidos`", _sin_destruidos),
            ],
            rojo_de_preservacion,
            "--solo-composicion-preserva",
        ),
        (
            "ROJO DE R173",
            [
                ("dos cuantizaciones del mismo modelo contadas como dos", _dos_cuantizaciones),
                ("`modelos_distintos` escrito a mano", _modelos_contados_a_mano),
                ("pool homogeneo declarado con siete modelos", _homogeneo_sin_serlo),
                ("pool sin el techo del eje", _sin_techo),
                ("celda sin `modelo`", _celda_sin_modelo),
            ],
            rojo_de_pool,
            "--solo-pool-heterogeneo",
        ),
        (
            "ROJO DE R171 · las dos condiciones y el techo",
            [
                ("condicion de compra rebajada a 72,60", _compra_rebajada),
                ("`delta_puntos` del techo escrito a mano", _techo_escrito_a_mano),
                ("el techo diciendo que paga MAS que la compra", _techo_que_paga_mas_que_la_compra),
                ("artefacto sin `quien_decide`", _sin_quien_decide),
                ("artefacto sin el numero que la compra daria", _sin_el_numero_de_la_compra),
            ],
            rojo_de_condiciones,
            "--solo-dos-condiciones",
        ),
        (
            "ROJO DE R170 · el censo y el lote",
            [
                ("un lote que pierde una cifra", _lote_que_cambia_una_cifra),
                ("un lote con el multiconjunto distinto", _lote_sin_multiconjunto),
                ("un censo sin el comando que lo produce", _censo_sin_comando),
                ("el inventario sin el contrato de generacion", _sin_el_contrato),
            ],
            rojo_de_traduccion,
            "--solo-idioma-ingles",
        ),
        (
            "ROJO DE R126 · los cuatro ejes",
            [
                ("un eje que cuenta sin `resolucion_declarada`", _sin_resolucion_declarada),
                ("la suma de los pasos escrita a mano", _suma_escrita_a_mano),
                ("una resolucion de capacidad que no es 1/n", _capacidad_que_no_es_uno_entre_n),
                ("un eje retirado devuelto al calculo sin tocar la suma", _eje_retirado_que_cuenta),
            ],
            rojo_de_ejes,
            "--solo-resolucion-eje",
        ),
    ]
    todos = [_etapa(titulo, casos, aplicar, bandera) for titulo, casos, aplicar, bandera in etapas]

    # Los dos unicos rojos que **no** rompen un JSON: rompen el documento. Una regla que solo mira
    # el artefacto se cree lo que el artefacto dice de si mismo, y eso es lo que R170 prohibe. La
    # primera version de este rojo no disparaba porque la frase de prueba **no tenia tildes**.
    print("\n=== ROJO DE R170 · la prosa dentro del documento ===")
    casos_prosa = [
        ("prosa en espanol CON tildes", "\nLa traducci\u00f3n est\u00e1 mal escrita aqu\u00ed.\n"),
        (
            "prosa en espanol SIN tildes",
            "\nLa traduccion no se ha terminado de verdad y se queda asi.\n",
        ),
    ]
    todos.extend(rojo_de_prosa(etiqueta, texto) for etiqueta, texto in casos_prosa)
    codigo, cola = corre("--solo-idioma-ingles")
    print(f"\ntras restaurar: rc={codigo}")
    print(f"  {cola}")
    todos.append(codigo == 0)

    total = sum(len(casos) for _, casos, _, _ in etapas) + len(casos_prosa)
    if all(todos):
        print(f"\n{total} rojos demostrados y restaurados; las reglas vuelven a estar en verde")
        return 0
    print(f"\n{total} rojos intentados y alguno NO se cazo: la puerta tiene un hueco")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
