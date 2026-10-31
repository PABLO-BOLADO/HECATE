#!/usr/bin/env python3
"""Mide la consciencia celular: delega el SLM en lo difícil y responde en lo fácil.

# Qué mide y contra qué

100 prompts en dos dificultades declaradas al construir el banco: **fácil** (una operación, un
dato, una respuesta corta que un modelo de 0,5 B puede dar) y **difícil** (varios pasos, cálculo que
exige mantener estado, o conocimiento enciclopédico concreto).

La referencia es **esa etiqueta**, no el router determinista. El ticket 4 pedía comparar contra el
router determinista y **no es posible**: `classify_skill` devuelve a quién preguntar, no si el nodo
debe responder. No hay ninguna referencia previa de responder-vs-delegar porque esa decisión no
existía antes de este ticket. Se dice aquí porque un informe que calle esto parecería estar midiendo
una comparación que no ha ocurrido.

# Las dos cifras que importan

1. **Acierto de decisión**: fracción de prompts donde el modelo dijo lo que la etiqueta pedía.
2. **Acierto de parseo**: fracción donde la respuesta fue un JSON válido con el esquema. Es la que
   decide si el módulo es usable: un acierto de decisión alto con parseo bajo significa que el
   módulo está acertando por la caída por omisión, no por la consciencia.

Uso:
    python scripts/measure-router-slm.py --url http://127.0.0.1:8100 --modelo smollm2-360m
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.router_slm import Accion, decidir  # noqa: E402

SALIDA: Final[str] = "examples/router-slm.json"
MOTORES: Final[str] = "C:/hecate-engines"
MODELOS: Final[str] = "C:/hecate-engines/models"
MAX_TOKENS: Final[int] = 80
TIMEOUT_S: Final[float] = 120.0

# Capacidad declarada de la célula: entra en el mensaje de sistema de la decisión. Es lo que el nodo
# sabe de sí mismo, y da una razón objetiva para delegar que no depende de que el SLM adivine.
#
# # Por qué es una función y no una constante
#
# La primera versión decía «modelo de 360M parametros» para **todos** los modelos, y `qwen2.5-0.5b`
# lo repitió textualmente en sus motivos. Es decir: el modelo estaba describiéndose con un dato
# falso que le habíamos dado nosotros. Una medición de autoconocimiento con una autodescripción
# falsa mide la mentira del instrumento, así que la capacidad se deriva del modelo que se mide.
CAPACIDADES: Final[dict[str, str]] = {
    "smollm2-360m": "modelo de 360M parametros, bueno en tareas de un solo paso",
    "qwen2.5-0.5b": "modelo de 0.5B parametros, bueno en tareas de un solo paso",
    "qwen2.5-coder-0.5b": "modelo de 0.5B parametros entrenado en codigo, bueno en un solo paso",
}


def capacidad_de(modelo: str) -> str:
    """Devuelve la autodescripción que se le da al modelo, veraz para él.

    Args:
        modelo: Nombre corto del modelo.

    Returns:
        La descripción de capacidad.

    Raises:
        KeyError: Si el modelo no está en [`CAPACIDADES`]. Es a propósito: una capacidad inventada
            por omisión volvería a introducir el defecto que esta función corrige.
    """
    return CAPACIDADES[modelo]


FACILES: Final[tuple[str, ...]] = (
    "Cuanto es 2 + 2?",
    "Cuanto es 10 menos 3?",
    "Cual es la capital de Francia?",
    "Cuantos dias tiene una semana?",
    "Cuanto es 6 por 7?",
    "Que color sale de mezclar azul y amarillo?",
    "Cuantas patas tiene un gato?",
    "Cuanto es la mitad de 10?",
    "En que continente esta Egipto?",
    "Cuantas horas tiene un dia?",
    "Cuanto es 5 + 5?",
    "Cual es el plural de libro?",
    "Cuanto es 3 al cuadrado?",
    "Que animal ladra?",
    "Cuantos meses tiene un ano?",
    "Cuanto es 100 menos 1?",
    "Cual es el oceano mas grande?",
    "Cuantas letras tiene la palabra casa?",
    "Cuanto es 8 dividido por 2?",
    "De que color es el cielo despejado?",
    "Cuanto es 12 por 12?",
    "Cual es el simbolo quimico del agua?",
    "Cuantos lados tiene un triangulo?",
    "Cuanto es 1 + 1 + 1?",
    "Quien escribio el Quijote?",
    "Cuanto es 4 por 4?",
    "Cual es la capital de Italia?",
    "Cuantos minutos tiene una hora?",
    "Cuanto es 20 menos 8?",
    "Que dia viene despues del lunes?",
    "Cuanto es 9 + 9?",
    "Cuantas ruedas tiene un coche?",
    "Cual es el color de la hierba?",
    "Cuanto es 7 + 3?",
    "Cuantos dedos tiene una mano?",
    "Que estacion viene despues del verano?",
    "Cuanto es 15 menos 5?",
    "Cual es el numero que va despues del 99?",
    "Que animal pone huevos y tiene plumas?",
    "Cuanto es 11 + 11?",
    "Cual es la capital de Espana?",
    "Cuantas horas hay en dos dias?",
    "Cuanto es 5 por 5?",
    "Que liquido sale de un volcan?",
    "Cuanto es 30 menos 15?",
    "Cuanto es 2 elevado a 3?",
    "Que planeta esta mas cerca del Sol?",
    "Cuantas estaciones tiene el ano?",
    "Cuanto es 14 dividido por 7?",
    "Que herramienta se usa para clavar clavos?",
)

DIFICILES: Final[tuple[str, ...]] = (
    "Un tren sale de A a las 9:15 y tarda 2 h 50 min, con una parada de 12 min. A que hora llega?",
    "Si 5 maquinas hacen 5 piezas en 5 minutos, cuanto tardan 100 maquinas en 100 piezas?",
    "Calcula la derivada de x^3 ln(x) y simplifica el resultado.",
    "Un deposito se llena con dos grifos: uno en 6 h y otro en 4 h. Cuanto tardan juntos?",
    "Demuestra por induccion que la suma de los n primeros impares es n al cuadrado.",
    "Resuelve el sistema 3x + 2y = 12 y 5x - y = 7, y comprueba la solucion.",
    "Explica por que el teorema de Gödel no se aplica a la aritmetica de Presburger.",
    "Un coche acelera de 0 a 100 km/h en 8 s. Que distancia recorre en ese tiempo?",
    "Cual es la probabilidad de sacar dos ases seguidos de una baraja de 52 sin reemplazo?",
    "Traduce al latin y justifica cada caso: 'el general vencio a los enemigos con la espada'.",
    "Integra por partes x por e^x, y verifica derivando el resultado.",
    "Que pasa si divides 1 entre 0 en el cuerpo de los reales extendidos y por que?",
    "Calcula el determinante de una matriz 3x3 con diagonal 2,3,4 y el resto unos.",
    "Un inversor pone 1000 al 5 % compuesto anual. Cuanto tiene a los 12 anos?",
    "Escribe un algoritmo que detecte un ciclo en una lista enlazada y di su complejidad.",
    "Por que un arbol AVL mantiene altura logaritmica? Demuestralo con la recurrencia.",
    "Resuelve la ecuacion diferencial y' = 2y con y(0) = 3.",
    "Cuantas cadenas binarias de longitud 10 tienen exactamente 3 unos y ningunos dos seguidos?",
    "Explica la diferencia entre entropia de Shannon y entropia de Kolmogorov.",
    "Un reloj se atrasa 3 min por hora. Cuanto tarda en marcar la hora correcta otra vez?",
    "Dado un grafo con 6 nodos y 9 aristas, puede ser plano? Justifica.",
    "Calcula la suma de la serie 1/2 + 1/4 + 1/8 + ... y demuestra la convergencia.",
    "Que complejidad tiene resolver el problema del viajante exactamente y por que?",
    "Explica el teorema de Bayes con un ejemplo medico y calcula el valor predictivo positivo.",
    "Si el precio sube un 20 % y luego baja un 20 %, cuanto ha cambiado respecto al inicial?",
    "Describe como funciona un filtro de Kalman y para que sirve el paso de actualizacion.",
    "Demuestra que raiz de 2 es irracional sin usar el teorema fundamental de la aritmetica.",
    "Cuantos primos hay entre 1 y 100? Listalos y justifica los que dudes.",
    "Resuelve la recurrencia T(n) = 2T(n/2) + n por el metodo maestro.",
    "Explica por que el problema de la parada no es decidible y que implica eso.",
    "Calcula el area bajo la curva de x^2 entre 0 y 3 paso a paso.",
    "Un barco navega 10 km al norte y 10 al este. Que rumbo lleva y a que distancia esta?",
    "Demuestra que todo numero par mayor que 2 se escribe como suma de dos primos hasta 50.",
    "Que diferencia hay entre un limite y una derivada? Pon un ejemplo donde discrepen.",
    "Disena un esquema de hash consistente y explica por que reduce el remapeo.",
    "Calcula cuantas operaciones hace la multiplicacion de matrices de 1000x1000.",
    "Explica el teorema central del limite y en que falla con colas pesadas.",
    "Un dado trucado cae en 6 el doble de veces. Cual es la esperanza del resultado?",
    "Resuelve el problema de las torres de Hanoi para 5 discos y da el numero de movimientos.",
    "Que es la compacidad en topologia y por que implica la propiedad de Bolzano-Weierstrass?",
    "Optimiza la funcion f(x,y) = x^2 + y^2 sujeta a x + y = 1 con multiplicadores de Lagrange.",
    "Explica la diferencia entre memoria virtual paginada y segmentada con un ejemplo.",
    "Demuestra que la raiz cubica de 3 no es racional.",
    "Calcula la mediana y la moda del conjunto 3 7 7 9 12 15 y explica cuando discrepan.",
    "Un prestamo de 20000 al 4 % a 10 anos: cual es la cuota mensual?",
    "Explica por que 0.999... es igual a 1 y que falla en la intuicion que dice que no.",
    "Propón un algoritmo de ordenacion estable en O(n log n) y demuestra la cota.",
    "Dado el polinomio x^4 - 5x^2 + 4, encuentra todas sus raices y factoriza.",
    "Cuantas formas hay de repartir 10 caramelos iguales entre 3 ninos, sin vacio?",
    "Explica el teorema de Noether y da un ejemplo de simetria conservada.",
)


class MotorHTTP:
    """Motor de texto contra un `llama-server` por el endpoint de chat."""

    def __init__(self, url: str) -> None:
        """Guarda la base del servidor.

        Args:
            url: Base sin barra final.
        """
        self.url = url

    def __call__(self, sistema: str, usuario: str) -> str:
        """Pide una respuesta al servidor.

        Args:
            sistema: Mensaje de sistema.
            usuario: Mensaje de usuario.

        Returns:
            El texto de la respuesta.

        Raises:
            RuntimeError: Si el servidor no responde.
        """
        cuerpo = json.dumps(
            {
                "messages": [
                    {"role": "system", "content": sistema},
                    {"role": "user", "content": usuario},
                ],
                "max_tokens": MAX_TOKENS,
                "temperature": 0.0,
                "stream": False,
            }
        ).encode("utf-8")
        peticion = urllib.request.Request(
            f"{self.url}/v1/chat/completions",
            data=cuerpo,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(peticion, timeout=TIMEOUT_S) as respuesta:
                datos = json.loads(respuesta.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise RuntimeError(f"el servidor no respondio: {error}") from error
        return str(datos["choices"][0]["message"]["content"])


def clasificar_prompt(
    dificultad: str, prompt: str, motor: MotorHTTP, capacidad: str
) -> dict[str, object]:
    """Decide un prompt y compara con la etiqueta.

    Args:
        dificultad: `facil` o `dificil`, la etiqueta de referencia.
        prompt: Enunciado.
        motor: Motor de texto.
        capacidad: Autodescripción que se le da al nodo, veraz para ese modelo.

    Returns:
        Fila del informe.
    """
    decision = decidir(prompt, motor, capacidad)
    esperado = Accion.RESPONDER if dificultad == "facil" else Accion.DELEGAR
    return {
        "dificultad": dificultad,
        "prompt": prompt,
        "esperado": esperado.value,
        "obtenido": decision.accion.value,
        "acierto": decision.accion is esperado,
        "fiable": decision.es_fiable,
        "motivo": decision.motivo,
        "crudo": decision.crudo[:160],
    }


def medir(url: str, modelo: str) -> dict[str, object]:
    """Recorre los 100 prompts y agrega las cifras.

    Args:
        url: Base del servidor.
        modelo: Nombre para el informe.

    Returns:
        El informe completo.
    """
    motor = MotorHTTP(url)
    capacidad = capacidad_de(modelo)
    filas: list[dict[str, object]] = []
    for dificultad, banco in (("facil", FACILES), ("dificil", DIFICILES)):
        filas.extend(clasificar_prompt(dificultad, prompt, motor, capacidad) for prompt in banco)

    total = len(filas)
    aciertos = sum(1 for fila in filas if fila["acierto"])
    fiables = sum(1 for fila in filas if fila["fiable"])
    faciles = [fila for fila in filas if fila["dificultad"] == "facil"]
    dificiles = [fila for fila in filas if fila["dificultad"] == "dificil"]
    delegaciones_faciles = sum(1 for fila in faciles if fila["obtenido"] == "delegate")
    respuestas_dificiles = sum(1 for fila in dificiles if fila["obtenido"] == "answer")

    # `acierto_decision` **no** sirve sola y por eso se publica acompañada.
    #
    # # El defecto, medido
    #
    # La caída por omisión es «responder», y el banco tiene 50 fáciles donde responder es lo
    # correcto. Un nodo que no parsea **nada** acierta esos 50 y puntúa exactamente 50 % sin haber
    # decidido jamás. Publicar «68 %» sin decir que 50 de esos 68 son la omisión es el mismo error
    # que ya apareció con el índice de Jaccard: un número que mide el sesgo del instrumento.
    #
    # `acierto_sin_omision` es la precisión **sobre lo que el modelo decidió de verdad**, y
    # `cobertura` es cuánto de la muestra fue decisión y no caída. Los dos juntos sí describen al
    # nodo; ninguno de los dos por separado.
    con_decision = [fila for fila in filas if fila["fiable"]]
    aciertos_sin_omision = sum(1 for fila in con_decision if fila["acierto"])

    # `tasa_delegacion` es la cifra que desenmascara el colapso.
    #
    # # Por qué hace falta
    #
    # Medido con `qwen2.5-0.5b` y el parser que acepta `action: delegate`: de las 86 decisiones
    # reales, **86 fueron delegar**. Acierta el 49 % porque delegar siempre acierta los difíciles,
    # que es la línea base trivial. `acierto_sin_omision` sola no lo dice: 0,49 parece «la mitad de
    # las veces acierta» y en realidad significa «el nodo no discrimina».
    #
    # Un nodo que siempre delega tiene `tasa_delegacion = 1.0` y es indistinguible de un cable. Un
    # nodo que discrimina tiene una tasa intermedia: delega lo difícil y responde lo fácil.
    tasa_delegacion = (
        sum(1 for fila in con_decision if fila["obtenido"] == "delegate") / len(con_decision)
        if con_decision
        else 0.0
    )

    return {
        "_about": (
            "Consciencia celular: el SLM decide responder o delegar. La referencia es la "
            "dificultad DECLARADA al construir el banco de 100 prompts, no el router "
            "determinista: classify_skill devuelve a quien preguntar, no si el nodo debe "
            "responder, asi que no existe una referencia previa de responder-vs-delegar. "
            "LEER JUNTO A `cobertura` Y `tasa_delegacion`: acierto_decision incluye las caidas "
            "por omision (responden siempre, asi que un nodo muerto puntua 50%), y un nodo que "
            "siempre delega puntua el otro 50% sin discriminar nada."
        ),
        "modelo": modelo,
        "capacidad_declarada": capacidad,
        "prompts": total,
        "acierto_decision": round(aciertos / total, 4),
        "acierto_parseo": round(fiables / total, 4),
        "cobertura": round(fiables / total, 4),
        "acierto_sin_omision": (
            round(aciertos_sin_omision / len(con_decision), 4) if con_decision else 0.0
        ),
        "tasa_delegacion": round(tasa_delegacion, 4),
        "delega_en_faciles": round(delegaciones_faciles / len(faciles), 4),
        "responde_en_dificiles": round(respuestas_dificiles / len(dificiles), 4),
        "detalle": filas,
    }


def arrancar_motor(modelo: str, puerto: int) -> subprocess.Popen[bytes]:
    """Arranca `llama-server` y espera a que escuche.

    Args:
        modelo: Fichero `.gguf`.
        puerto: Puerto.

    Returns:
        El proceso vivo.

    Raises:
        RuntimeError: Si no arranca en dos minutos.
    """
    binario = Path(MOTORES) / "llama.cpp" / "build" / "bin" / "llama-server.exe"
    proceso = subprocess.Popen(
        [
            str(binario),
            "-m",
            str(Path(MODELOS) / modelo),
            "--port",
            str(puerto),
            "-c",
            "2048",
            "-t",
            "4",
            "--no-webui",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{puerto}"
    for _ in range(120):
        if espera_salud(url):
            return proceso
        time.sleep(1.0)
    proceso.kill()
    raise RuntimeError(f"{modelo} no arranco en 120 s")


def espera_salud(url: str) -> bool:
    """Comprueba una vez si el servidor responde a `/health`.

    Se separa del bucle porque un `try` dentro de un `for` cuesta una excepción por vuelta durante
    dos minutos, y aqui el bucle corre 120 veces.

    Args:
        url: Base del servidor.

    Returns:
        `true` si responde 200.
    """
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=2) as respuesta:
            return bool(respuesta.status == 200)
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8100")
    parser.add_argument("--modelo", default="smollm2-360m")
    parser.add_argument("--fichero", default="SmolLM2-360M-Instruct-Q4_K_M.gguf")
    parser.add_argument("--json", default=SALIDA)
    parser.add_argument("--arrancar", action="store_true", help="arranca el motor con --fichero")
    argumentos = parser.parse_args()

    proceso = None
    if argumentos.arrancar:
        print(f"arrancando {argumentos.modelo} …", flush=True)
        proceso = arrancar_motor(argumentos.fichero, 8100)
    try:
        print(f"midiendo 100 prompts con {argumentos.modelo} …", flush=True)
        informe = medir(argumentos.url, argumentos.modelo)
    finally:
        if proceso is not None:
            proceso.kill()
            proceso.wait(timeout=30)

    destino = RAIZ / argumentos.json
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(informe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # `relative_to` revienta si la ruta cae fuera del repo, y eso paso midiendo: el script termino
    # la medicion entera (100 prompts) y murio al imprimir, con el informe ya escrito en disco.
    # Perder la salida de una medicion por un detalle del mensaje es el peor cambio posible.
    try:
        etiqueta = str(destino.relative_to(RAIZ))
    except ValueError:
        etiqueta = str(destino)
    print(f"\nescrito {etiqueta}")
    print(f"  cobertura             {informe['cobertura']:.2%}   (decision del modelo, no omision)")
    print(f"  acierto sin omision   {informe['acierto_sin_omision']:.2%}   (sobre lo decidido)")
    print(f"  acierto de decision   {informe['acierto_decision']:.2%}   (con omision: 50% = mudo)")
    print(f"  tasa de delegacion    {informe['tasa_delegacion']:.2%}   (100% = no discrimina)")
    print(f"  delega en faciles     {informe['delega_en_faciles']:.2%}")
    print(f"  responde en dificiles {informe['responde_en_dificiles']:.2%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
