"""Genera los dos bancos componibles de la ronda 87 (R116) y su sello.

Cada tarea lleva SU particion escrita a mano (ADR 0145). La condicion de componibilidad es
estructural y la comprueba `scripts/check-banco-componible.py` **despues**: ninguna pieza sola
produce la referencia de la tarea. Si sale una infraccion, se corrige la tarea, no el criterio.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

EJEMPLOS = Path("C:/Users/josep/OneDrive/Escritorio/HECATE/examples")


def _t(  # noqa: PLR0917 - seis campos nombrados en cada llamada, todos necesarios
    id_: str,
    enunciado: str,
    referencia: str,
    piezas: list[tuple[str, str]],
    kw: list[str],
    cat: str,
) -> dict:
    return {
        "id": id_,
        "categoria": cat,
        "enunciado": enunciado,
        "referencia": referencia,
        "keywords": kw,
        "piezas": [
            {"paso": i, "texto": t, "referencia": r, "keywords": kw[:2]}
            for i, (t, r) in enumerate(piezas, start=1)
        ],
    }


MATEMATICAS = [
    _t(
        "m01",
        "Ana tiene 12 canicas, Bruno el triple que Ana y Carla 5 menos que Bruno. "
        "¿Cuantas canicas tienen entre los tres?",
        "79",
        [
            ("canicas de Ana", "12"),
            ("canicas de Bruno: 3 x 12", "36"),
            ("canicas de Carla: 36 - 5", "31"),
        ],
        ["canicas", "triple", "total"],
        "matematicas",
    ),
    _t(
        "m02",
        "Dos trenes salen al encuentro separados por 280 km, a 60 y 80 km/h. "
        "¿En cuantos minutos se cruzan?",
        "120",
        [
            ("velocidad conjunta: 60 + 80", "140"),
            ("tiempo: 280 / 140", "2"),
            ("comprobacion: 140 x 2 = 280", "280"),
        ],
        ["trenes", "encuentro", "minutos"],
        "matematicas",
    ),
    _t(
        "m03",
        "Un articulo cuesta 240 EUR. Se aplica 15 % de descuento y luego 21 % de IVA "
        "sobre el precio rebajado. ¿Precio final?",
        "246.84",
        [
            ("descuento: 15 % de 240", "36"),
            ("precio rebajado: 240 - 36", "204"),
            ("IVA: 21 % de 204", "42.84"),
        ],
        ["descuento", "iva", "precio"],
        "matematicas",
    ),
    _t(
        "m04",
        "Reparto 840 EUR entre tres personas en proporcion 2:3:5. ¿Cuanto recibe la del medio?",
        "252",
        [
            ("total a repartir", "840"),
            ("partes: 2+3+5", "10"),
            ("valor de una parte: 840/10", "84"),
        ],
        ["reparto", "proporcion", "partes"],
        "matematicas",
    ),
    _t(
        "m05",
        "Una piscina se llena con el grifo A en 6 h y con el B en 4 h. "
        "¿Cuantas horas con los dos a la vez?",
        "2.4",
        [
            ("caudal de A por hora", "0.1667"),
            ("caudal de B por hora", "0.25"),
            ("caudal conjunto", "0.4167"),
        ],
        ["grifo", "caudal", "horas"],
        "matematicas",
    ),
    _t(
        "m06",
        "Tras subir un 20 % un precio vale 96 EUR. ¿Cuanto valia antes?",
        "80",
        [("subida aplicada", "20"), ("factor: 1 + 0,20", "1.2"), ("precio final", "96")],
        ["porcentaje", "precio", "original"],
        "matematicas",
    ),
    _t(
        "m07",
        "Un deposito de 1200 L pierde 15 L/min. ¿En cuantos minutos se vacia?",
        "80",
        [
            ("caudal de perdida", "15"),
            ("capacidad del deposito", "1200"),
            ("a los 40 min se han perdido 600 L", "600"),
        ],
        ["deposito", "caudal", "vaciado"],
        "matematicas",
    ),
    _t(
        "m08",
        "Notas 7 (peso 2), 8 (peso 3) y 5 (peso 5). ¿Media ponderada?",
        "6.3",
        [("7 x 2", "14"), ("8 x 3", "24"), ("5 x 5", "25")],
        ["media", "ponderada", "notas"],
        "matematicas",
    ),
    _t(
        "m09",
        "5000 EUR al 3 % anual simple durante 4 anos. ¿Interes total?",
        "600",
        [
            ("interes de un ano: 3 % de 5000", "150"),
            ("anos", "4"),
            ("capital por anos: 5000 x 4", "20000"),
        ],
        ["interes", "simple", "capital"],
        "matematicas",
    ),
    _t(
        "m10",
        "Cilindro de radio 3 y altura 10. Volumen con pi = 3,1416, redondeado a dos decimales.",
        "282.74",
        [("radio al cuadrado", "9"), ("area de la base: 9 x 3,1416", "28.2744"), ("altura", "10")],
        ["cilindro", "volumen", "radio"],
        "matematicas",
    ),
    _t(
        "m11",
        "Un producto de 100 EUR sube un 25 % y luego baja un 20 %. ¿Precio final?",
        "100",
        [
            ("subida sobre 100", "25"),
            ("precio tras la subida", "125"),
            ("bajada: 20 % de 125", "20"),
        ],
        ["porcentaje", "subida", "bajada"],
        "matematicas",
    ),
    _t(
        "m12",
        "Dos numeros suman 45 y su diferencia es 13. ¿Cual es el mayor?",
        "29",
        [("suma", "45"), ("diferencia", "13"), ("el menor", "16")],
        ["numeros", "suma", "diferencia"],
        "matematicas",
    ),
    _t(
        "m13",
        "Un coche recorre 240 km en 3 h. ¿Cuantas horas tarda en 400 km a la misma velocidad?",
        "5",
        [
            ("velocidad: 240 / 3", "80"),
            ("horas del primer tramo", "3"),
            ("distancia del primer tramo", "240"),
        ],
        ["velocidad", "tiempo", "distancia"],
        "matematicas",
    ),
    _t(
        "m14",
        "3 kg a 4,20 EUR/kg y 2 kg a 5,50 EUR/kg. ¿Coste total?",
        "23.6",
        [
            ("coste del primer lote: 3 x 4,20", "12.6"),
            ("coste del segundo: 2 x 5,50", "11"),
            ("kilos totales", "5"),
        ],
        ["precio", "kilos", "coste"],
        "matematicas",
    ),
    _t(
        "m15",
        "El 30 % de un numero es 54. ¿Cual es el numero?",
        "180",
        [("porcentaje", "30"), ("parte conocida", "54"), ("factor: 30/100", "0.3")],
        ["porcentaje", "numero", "parte"],
        "matematicas",
    ),
    _t(
        "m16",
        "1000 EUR al 10 % compuesto durante 2 anos. ¿Capital final?",
        "1210",
        [
            ("interes del ano 1", "100"),
            ("capital al empezar el ano 2", "1100"),
            ("interes del ano 2", "110"),
        ],
        ["interes", "compuesto", "capital"],
        "matematicas",
    ),
    _t(
        "m17",
        "Trapecio de bases 8 y 12 y altura 5. ¿Area?",
        "50",
        [("suma de las bases", "20"), ("altura", "5"), ("media de las bases", "10")],
        ["trapecio", "area", "bases"],
        "matematicas",
    ),
    _t(
        "m18",
        "Un grifo llena 3/8 de un deposito en 45 min. ¿Cuantos minutos tarda en llenarlo entero?",
        "120",
        [
            ("minutos empleados", "45"),
            ("numerador de la fraccion", "3"),
            ("denominador de la fraccion", "8"),
        ],
        ["grifo", "fraccion", "deposito"],
        "matematicas",
    ),
    _t(
        "m19",
        "Descuento del 35 % sobre 180 EUR. ¿Cuanto se paga?",
        "117",
        [
            ("importe descontado: 35 % de 180", "63"),
            ("porcentaje", "35"),
            ("precio de partida", "180"),
        ],
        ["descuento", "precio", "pago"],
        "matematicas",
    ),
    _t(
        "m20",
        "Un viaje de 150 km a 75 km/h y 200 km a 100 km/h. ¿Velocidad media del viaje completo?",
        "87.5",
        [("kilometros totales", "350"), ("horas totales", "4"), ("horas del primer tramo", "2")],
        ["velocidad", "media", "viaje"],
        "matematicas",
    ),
]

RAZONAMIENTO = [
    _t(
        "r01",
        "2, 6, 12, 20, 30, ... ¿Que numero sigue?",
        "42",
        [
            ("primera diferencia: 6 - 2", "4"),
            ("segunda diferencia: 12 - 6", "6"),
            ("tercera diferencia: 20 - 12", "8"),
        ],
        ["sucesion", "diferencias", "siguiente"],
        "razonamiento",
    ),
    _t(
        "r02",
        "1, 3, 9, 27, ... ¿Que numero sigue?",
        "81",
        [("razon entre terminos", "3"), ("ultimo termino dado", "27"), ("penultimo termino", "9")],
        ["sucesion", "geometrica", "siguiente"],
        "razonamiento",
    ),
    _t(
        "r03",
        "Si un tren sale a las 9:15 y el viaje dura 2 h 50 min, ¿a que hora llega?",
        "12:05",
        [
            ("hora de salida", "9:15"),
            ("duracion en horas y minutos", "2h50"),
            ("duracion en minutos", "150"),
        ],
        ["hora", "llegada", "duracion"],
        "razonamiento",
    ),
    _t(
        "r04",
        "¿Cuantos numeros de 1 a 100 son multiplos de 3 o de 5?",
        "47",
        [("multiplos de 3", "33"), ("multiplos de 5", "20"), ("multiplos de ambos (de 15)", "6")],
        ["multiplos", "conjuntos", "inclusion"],
        "razonamiento",
    ),
    _t(
        "r05",
        "Si 3 maquinas hacen 3 piezas en 3 minutos, ¿cuanto tardan 9 maquinas en 9 piezas?",
        "3 minutos",
        [
            ("cada maquina hace una pieza en el tiempo dado", "una pieza por maquina"),
            ("las 9 maquinas trabajan a la vez", "en paralelo"),
            ("piezas por maquina necesarias", "una cada una"),
        ],
        ["maquinas", "piezas", "tiempo"],
        "razonamiento",
    ),
    _t(
        "r06",
        "Un caracol sube 3 m de dia y resbala 2 m de noche en un pozo de 10 m. "
        "¿En cuantos dias sale?",
        "8",
        [("subida diurna", "3"), ("resbalon nocturno", "2"), ("avance neto por dia", "1")],
        ["caracol", "pozo", "dias"],
        "razonamiento",
    ),
    _t(
        "r07",
        "Si 5 obreros hacen una obra en 12 dias, ¿cuantos dias tardan 15 obreros?",
        "4",
        [
            ("obreros iniciales", "5"),
            ("dias iniciales", "12"),
            ("jornadas-obrero totales: 5 x 12", "60"),
        ],
        ["obreros", "obra", "dias"],
        "razonamiento",
    ),
    _t(
        "r08",
        "¿Cuantos apretones de manos hay entre 8 personas si todas se saludan una vez?",
        "28",
        [("personas", "8"), ("saludos por persona", "7"), ("pares ordenados: 8 x 7", "56")],
        ["saludos", "combinatoria", "personas"],
        "razonamiento",
    ),
    _t(
        "r09",
        "Un reloj se adelanta 3 minutos cada hora. ¿Cuantos minutos se adelanta en un dia?",
        "72",
        [("adelanto por hora", "3"), ("horas de un dia", "24"), ("minutos de un dia", "1440")],
        ["reloj", "adelanto", "dia"],
        "razonamiento",
    ),
    _t(
        "r10",
        "En una urna hay 4 bolas rojas y 6 azules. ¿Probabilidad de sacar roja, en %?",
        "40",
        [("bolas rojas", "4"), ("bolas azules", "6"), ("bolas totales", "10")],
        ["probabilidad", "urna", "porcentaje"],
        "razonamiento",
    ),
    _t(
        "r11",
        "¿Cuantos cuadrados hay en total en una cuadricula de 3 x 3?",
        "14",
        [("cuadrados de 1 x 1", "9"), ("cuadrados de 2 x 2", "4"), ("cuadrados de 3 x 3", "1")],
        ["cuadrados", "cuadricula", "conteo"],
        "razonamiento",
    ),
    _t(
        "r12",
        "Si hoy es martes, ¿que dia de la semana sera dentro de 100 dias?",
        "jueves",
        [("dias que se avanzan", "100"), ("dias de la semana", "7"), ("resto de 100 entre 7", "2")],
        ["calendario", "semana", "resto"],
        "razonamiento",
    ),
    _t(
        "r13",
        "Un padre tiene 40 anos y su hijo 10. ¿Dentro de cuantos anos lo doblara?",
        "20",
        [("edad del padre", "40"), ("edad del hijo", "10"), ("diferencia de edad", "30")],
        ["edades", "doble", "anos"],
        "razonamiento",
    ),
    _t(
        "r14",
        "¿Cuantos numeros entre 1 y 200 NO contienen el digito 7?",
        "162",
        [
            ("numeros con 7 en las decenas", "20"),
            ("numeros con 7 en las unidades", "20"),
            ("numeros que se cuentan dos veces (77 y 177)", "2"),
        ],
        ["digitos", "conteo", "complemento"],
        "razonamiento",
    ),
    _t(
        "r15",
        "Una caja pesa 12 kg mas que otra y entre las dos suman 30 kg. ¿Cuanto pesa la mas pesada?",
        "21",
        [
            ("suma de las dos", "30"),
            ("diferencia entre ellas", "12"),
            ("el doble de la ligera: 30 - 12", "18"),
        ],
        ["peso", "sistema", "diferencia"],
        "razonamiento",
    ),
    _t(
        "r16",
        "¿Cuantas diagonales tiene un octogono?",
        "20",
        [
            ("lados del octogono", "8"),
            ("vertices menos tres (n-3)", "5"),
            ("pares contados dos veces: 8 x 5", "40"),
        ],
        ["diagonales", "poligono", "combinatoria"],
        "razonamiento",
    ),
    _t(
        "r17",
        "Un deposito esta a 2/5 de su capacidad. Se anaden 60 L y queda a 4/5. "
        "¿Cual es su capacidad en litros?",
        "150",
        [("fraccion inicial", "0.4"), ("fraccion final", "0.8"), ("litros anadidos", "60")],
        ["fracciones", "deposito", "capacidad"],
        "razonamiento",
    ),
    _t(
        "r18",
        "¿Cuantos dias hay en 5 anos si uno de ellos es bisiesto?",
        "1826",
        [("dias de un ano normal", "365"), ("anos", "5"), ("dia extra del bisiesto", "1")],
        ["calendario", "bisiesto", "dias"],
        "razonamiento",
    ),
    _t(
        "r19",
        "Tres numeros consecutivos suman 72. ¿Cual es el mayor?",
        "25",
        [("suma de los tres", "72"), ("cuantos numeros son", "3"), ("el del medio: 72 / 3", "24")],
        ["consecutivos", "suma", "mayor"],
        "razonamiento",
    ),
    _t(
        "r20",
        "Una camisa cuesta un 20 % mas que un pantalon y entre las dos suman 220 EUR. "
        "¿Cuanto cuesta el pantalon?",
        "100",
        [
            ("suma de las dos prendas", "220"),
            ("factor de la camisa sobre el pantalon", "1.2"),
            ("factor total: 1 + 1,2", "2.2"),
        ],
        ["porcentaje", "sistema", "precio"],
        "razonamiento",
    ),
]


def sello(tareas: list[dict]) -> str:
    """sha256 sobre `[id, enunciado, referencia, keywords ordenadas]` en orden de id (R72)."""
    material = [
        [t["id"], t["enunciado"], t["referencia"], sorted(t["keywords"])]
        for t in sorted(tareas, key=lambda t: t["id"])
    ]
    crudo = json.dumps(material, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(crudo).hexdigest()


def escribir(nombre: str, categoria: str, tareas: list[dict]) -> None:
    """Escribe el banco **solo si pasa la auditoria de componibilidad**.

    La auditoria corre aqui, antes de calcular el sello y antes de escribir nada: si el banco no es
    componible, el script sale con 1 y no deja un fichero sellado que parezca valido. Es la
    condicion de R72 —la construccion ciega se demuestra, no se declara— aplicada al generador.
    """
    informe = _auditar(tareas)
    if not informe["componible"]:
        print(f"NO SE SELLA {nombre}: {informe['no_componibles']} tareas no componibles")
        for problema in informe["problemas"][:12]:
            print(f"  - {problema}")
        raise SystemExit(1)

    banco = {
        "generado_por": "scripts/build-bancos-v87.py",
        "categoria": categoria,
        "ronda": 87,
        "reglas": ["R116", "R72", "R91"],
        "adr": "docs/adr/0144-composable-banks.md",
        "tareas_n": len(tareas),
        "piezas_minimas": 3,
        "componible": True,
        "componible_auditadas": informe["auditadas"],
        "componible_no_componibles": informe["no_componibles"],
        "componible_alcance": informe["alcance"],
        "sello": sello(tareas),
        "sellado": True,
        "medido": False,
        "medido_motivo": (
            "la medicion de composicion exige 240 generaciones (40 tareas x 6 metodos) y esta "
            "ronda no las corre. El banco se entrega sellado y auditado; la medicion queda como "
            "propuesta con ADR. Publicar una ganancia sin generar seria una ganancia del banco."
        ),
        "tareas": tareas,
    }
    ruta = EJEMPLOS / nombre
    ruta.write_text(json.dumps(banco, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"{nombre:<34} {len(tareas):>3} tareas · "
        f"{informe['no_componibles']} no componibles · sello {banco['sello'][:16]}..."
    )


def _auditar(tareas: list[dict]) -> dict:
    """Carga `check-banco-componible.py` como modulo (tiene guiones en el nombre) y lo ejecuta.

    Se reutiliza el auditor en vez de copiar su logica: dos implementaciones del mismo criterio se
    separan a la primera correccion y entonces la puerta y el generador dejan de comprobar lo mismo.
    """
    ruta = Path(__file__).resolve().parent / "check-banco-componible.py"
    if "check_banco_componible" in sys.modules:
        return sys.modules["check_banco_componible"].auditar({"tareas": tareas})
    especificacion = importlib.util.spec_from_file_location("check_banco_componible", ruta)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["check_banco_componible"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo.auditar({"tareas": tareas})


if __name__ == "__main__":
    escribir("banco-matematicas-v87.json", "matematicas", MATEMATICAS)
    escribir("banco-razonamiento-v87.json", "razonamiento", RAZONAMIENTO)
