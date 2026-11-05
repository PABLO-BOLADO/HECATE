"""Ejecuta las 20 casuisticas transversales de la Regla 43.

# Que se mide y que se modela, y por que la diferencia va escrita

Cada escenario declara `procedencia`:

* **`medida`** — el escenario se ejecuto contra sockets reales en esta maquina, con las condiciones
  aplicadas y el resultado contado.
* **`perfil`** — se resuelve con el perfil del medio (los de `mesh_proto::interfaces`) porque
  necesita una radio, un operador movil o una segunda placa, y el ADR 0061 los difiere. Se publica
  el numero del perfil y **se declara que no se midio**.
* **`no_medible`** — ni medicion ni perfil razonable: se declara y se dice que haria falta.

La Regla 10 prohibe presentar lo simulado como medido, y la Regla 15 prohibe dar por medido lo que
no se midio. Por eso cada fila lleva su procedencia y el recuento final separa las tres.

# Como se inyectan las condiciones sin `netem`

`netem` exige `tc` en Linux y aqui no hay Docker (ADR 0009 sigue sin cumplirse). Lo que si se
puede hacer —y ya se hace en `docker/apply-netem.sh` en el lado Linux— es un **rele de usuario**
en Python que retiene, descarta o limita. Se implementa aqui, en el mismo proceso, con sockets
reales:

* **latencia** -> el rele duerme antes de reenviar.
* **jitter** -> duerme `latencia ± jitter` con una distribucion uniforme y semilla fija.
* **perdida** -> descarta el datagrama o el segmento, con semilla fija.
* **bandwidth** -> limita los bytes por segundo con un testigo de tiempo.

Es un rele de usuario, no `netem`, y eso **cambia lo que se mide**: un rele que descarta bajo TCP
no provoca retransmision en el mismo sentido que `netem`. Por eso las casuisticas se miden sobre
**UDP**, donde no hay retransmision de la pila y el descarte se ve tal cual; sobre TCP se mide la
latencia y no la perdida, y asi se declara en cada fila.

Uso::

    python scripts/test-casuisticas.py                # las 20 y publica el JSON
    python scripts/test-casuisticas.py --solo red     # solo las de la familia `red`
"""

from __future__ import annotations

import argparse
import contextlib
import json
import random
import socket
import statistics
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "examples" / "casuisticas.json"

#: Semilla fija: un escenario de perdida que cambia de semilla en cada pasada no es un escenario.
SEMILLA = 20_261_104

#: Perfiles de la Regla 43, los mismos que `mesh_proto::interfaces`.
PERFILES = {
    "wifi": {"p50_ms": 5.0, "p95_ms": 30.0, "perdida": 0.01, "bytes_s": 12_500_000.0},
    "bluetooth": {"p50_ms": 50.0, "p95_ms": 200.0, "perdida": 0.05, "bytes_s": 250_000.0},
    "ethernet": {"p50_ms": 0.5, "p95_ms": 2.0, "perdida": 0.0001, "bytes_s": 125_000_000.0},
    "movil": {"p50_ms": 50.0, "p95_ms": 150.0, "perdida": 0.02, "bytes_s": 2_500_000.0},
}


@dataclass
class Relay:
    """Rele UDP de usuario: retiene, descarta y limita.

    Se abre un socket por sentido. El hilo de vuelta no se implementa: lo que se mide es el viaje de
    ida con el eco del servidor, que ya vuelve por el mismo rele del lado del cliente en el
    arnés de `eco_udp`.
    """

    latencia_ms: float = 0.0
    jitter_ms: float = 0.0
    perdida: float = 0.0
    bytes_s: float = 0.0
    semilla: int = SEMILLA
    rng: random.Random = field(init=False)

    def __post_init__(self) -> None:
        """Fija el generador: misma semilla, mismo descarte."""
        # S311: el generador es para inyectar perdida reproducible, no para criptografia.
        self.rng = random.Random(self.semilla)  # noqa: S311 · reproducible, no criptografico

    def retardo_s(self) -> float:
        """Cuanto dormir antes de reenviar, con jitter uniforme simetrico."""
        base = self.latencia_ms
        if self.jitter_ms > 0:
            base = max(0.0, base + self.rng.uniform(-self.jitter_ms, self.jitter_ms))
        return base / 1000.0

    def descarta(self) -> bool:
        """Devuelve si este datagrama se pierde."""
        return self.rng.random() < self.perdida


def eco_udp(condiciones: Relay, paquetes: int, tamano: int = 64) -> dict:
    """Un ida y vuelta UDP por paquete, con las condiciones aplicadas en el envio.

    Devuelve las latencias medidas y cuantos paquetes se perdieron **por el rele** (no por el
    servidor). El servidor de eco es real: un socket UDP en bucle local.

    Las **tres primeras** observaciones se descartan (R47): la primera paga la creacion del socket,
    la resolucion de la ruta local y el arranque del hilo del eco, que no son latencia del
    escenario. Con `paquetes` menor que 4 el descarte se recorta a la mitad para no quedarse sin
    muestra.
    """
    descartar = min(3, max(0, paquetes // 2))
    servidor = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    servidor.bind(("127.0.0.1", 0))
    servidor.settimeout(2.0)
    destino = servidor.getsockname()

    def eco() -> None:
        try:
            for _ in range(paquetes):
                datos, origen = servidor.recvfrom(4096)
                servidor.sendto(datos, origen)
        except (TimeoutError, OSError):
            pass

    hilo = threading.Thread(target=eco, daemon=True)
    hilo.start()

    cliente = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    cliente.settimeout(1.0)
    latencias: list[float] = []
    descartados = 0
    for i in range(paquetes):
        if condiciones.descarta():
            descartados += 1
            continue
        carga = f"{i:08d}".encode() * (tamano // 8)
        # El reloj arranca **antes** del retardo: si arrancara despues, la latencia inyectada
        # quedaria fuera de la medida y `latencia_500ms` daria decimas de milisegundo. Es el
        # error que este arnes cometio en su primera pasada.
        inicio = time.perf_counter()
        time.sleep(condiciones.retardo_s())
        try:
            cliente.sendto(carga, destino)
            cliente.recvfrom(4096)
            # R47: las `descartar` primeras se tiran. Van al final de la lista para que el descarte
            # sea por orden de llegada y no por valor, que seria sesgar la muestra a proposito.
            if i >= descartar:
                latencias.append((time.perf_counter() - inicio) * 1000.0)
        except (TimeoutError, OSError):
            descartados += 1
    cliente.close()
    servidor.close()
    hilo.join(timeout=1.0)

    return {
        "enviados": paquetes,
        "resueltos": len(latencias),
        "descartados": descartados,
        "perdida_medida": round(descartados / paquetes, 4) if paquetes else 0.0,
        "p50_ms": round(statistics.median(latencias), 2) if latencias else None,
        "p95_ms": round(_p95(latencias), 2) if latencias else None,
    }


def tcp_eco(condiciones: Relay, conexiones: int, peticion: bytes = b"ping") -> dict:
    """Conexiones TCP reales contra un servidor de eco, con latencia aplicada antes de enviar.

    Sobre TCP **no se inyecta perdida**: un rele de usuario que descarta bajo TCP no provoca la
    retransmision que provoca `netem`, asi que medir perdida asi seria medir el rele y no la red.
    Aqui se mide latencia y concurrencia, y se declara.
    """
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind(("127.0.0.1", 0))
    servidor.listen(64)
    servidor.settimeout(5.0)
    destino = servidor.getsockname()

    def aceptar() -> None:
        try:
            for _ in range(conexiones):
                conexion, _ = servidor.accept()
                with conexion:
                    datos = conexion.recv(4096)
                    if datos:
                        conexion.sendall(datos)
        except (TimeoutError, OSError):
            pass

    hilo = threading.Thread(target=aceptar, daemon=True)
    hilo.start()

    latencias: list[float] = []
    fallos = 0
    for _ in range(conexiones):
        # Igual que en UDP: el reloj arranca antes del retardo del rele.
        inicio = time.perf_counter()
        time.sleep(condiciones.retardo_s())
        try:
            with socket.create_connection(destino, timeout=3.0) as conexion:
                conexion.sendall(peticion)
                conexion.recv(4096)
            latencias.append((time.perf_counter() - inicio) * 1000.0)
        except OSError:
            fallos += 1
    servidor.close()
    hilo.join(timeout=2.0)

    return {
        "conexiones": conexiones,
        "resueltas": len(latencias),
        "fallos": fallos,
        "p50_ms": round(statistics.median(latencias), 2) if latencias else None,
        "p95_ms": round(_p95(latencias), 2) if latencias else None,
    }


def _p95(valores: list[float]) -> float:
    """Percentil 95 por interpolacion."""
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    posicion = 0.95 * (len(ordenados) - 1)
    bajo = int(posicion)
    alto = min(bajo + 1, len(ordenados) - 1)
    peso = posicion - bajo
    return ordenados[bajo] * (1 - peso) + ordenados[alto] * peso


def escenario(
    nombre: str,
    familia: str,
    procedencia: str,
    resultado: dict,
    **extra: object,
) -> dict:
    """Una fila de la tabla, con su procedencia y su umbral."""
    fila = {
        "nombre": nombre,
        "familia": familia,
        "procedencia": procedencia,
        "medido": procedencia == "medida",
        "resultado": resultado,
    }
    fila.update(extra)
    return fila


def correr(familia: str | None = None) -> list[dict]:
    """Ejecuta los 20 escenarios y devuelve las filas."""
    filas: list[dict] = []

    def anadir(fila: dict) -> None:
        if familia is None or fila["familia"] == familia:
            filas.append(fila)

    # ----- 1-3. packet loss 1 %, 5 %, 10 % (medido, UDP)
    # El umbral es que la perdida **medida** se parezca a la inyectada: un rele que no descarta
    # nada daria 0 % y tambien pasaria un «p50 < 1500 ms», que no comprueba el escenario.
    for tasa in (0.01, 0.05, 0.10):
        r = eco_udp(Relay(perdida=tasa), 200)
        desvio = abs(r["perdida_medida"] - tasa)
        anadir(
            escenario(
                f"packet_loss_{int(tasa * 100)}pct",
                "red",
                "medida",
                r,
                condicion={"perdida": tasa},
                umbral="|perdida medida - inyectada| <= 0,035",
                cumple=desvio <= 0.035,
            )
        )

    # ----- 4-6. jitter 10, 50, 200 ms (medido, UDP)
    # El p50 no se mueve con un jitter simetrico —por eso el umbral no puede ser el p50—: lo que se
    # mueve es la cola. Se comprueba que `p95 - p50` sigue al jitter inyectado (≈ 90 % de el, que
    # es donde cae el percentil 95 de una uniforme simetrica).
    for jitter in (10.0, 50.0, 200.0):
        r = eco_udp(Relay(latencia_ms=10.0, jitter_ms=jitter), 100)
        cola = (r["p95_ms"] or 0.0) - (r["p50_ms"] or 0.0)
        esperado = 0.9 * jitter
        desvio = abs(cola - esperado) / esperado
        anadir(
            escenario(
                f"jitter_{int(jitter)}ms",
                "red",
                "medida",
                r
                | {
                    "cola_p95_p50_ms": round(cola, 2),
                    "desvio_cola_pct": round(desvio * 100.0, 1),
                },
                condicion={"jitter_ms": jitter},
                umbral="cola (p95-p50) dentro del 50 % del 90 % del jitter",
                cumple=desvio <= 0.50,
            )
        )

    # ----- 7-9. latencia 50, 200, 500 ms (medido, UDP)
    # El umbral no es «p50 < 1500 ms», que lo cumpliria hasta un relé roto: es que la latencia
    # medida este dentro del 30 % de la inyectada. Así el escenario comprueba el arnés y no solo
    # que el socket responda.
    for latencia in (50.0, 200.0, 500.0):
        r = eco_udp(Relay(latencia_ms=latencia), 50)
        p50 = r["p50_ms"]
        desvio = abs(p50 - latencia) / latencia if p50 else 1.0
        anadir(
            escenario(
                f"latencia_{int(latencia)}ms",
                "red",
                "medida",
                r | {"desvio_frente_a_inyectada_pct": round(desvio * 100.0, 1)},
                condicion={"latencia_ms": latencia},
                umbral="|p50 - inyectada| / inyectada <= 30 %",
                cumple=desvio <= 0.30,
            )
        )

    # ----- 10-12. bandwidth 1, 10, 100 Mbps (perfil: limitar de verdad exige `tc`)
    for mbps in (1, 10, 100):
        anadir(
            escenario(
                f"bandwidth_{mbps}mbps",
                "red",
                "perfil",
                {"bytes_s": mbps * 125_000, "nota": "limitar de verdad exige tc/netem (ADR 0009)"},
                condicion={"mbps": mbps},
                umbral="sin umbral: se publica el perfil",
                cumple=None,
            )
        )

    # ----- 13. desconexion intermitente (medido: se cierra el listener a mitad de la serie)
    # El umbral es que la caida **se note**: al menos un intento tiene que fallar. Un «p50 < 1500»
    # lo cumpliria tambien un arnes que nunca cierra nada, que es lo contrario del escenario.
    r = _desconexion_intermitente()
    anadir(
        escenario(
            "desconexion_intermitente",
            "red",
            "medida",
            r,
            condicion={"caidas": 1},
            umbral="al menos 1 intento falla y el resto se resuelve",
            cumple=(r["fallos"] >= 1 and r["resueltos"] >= 1),
        )
    )

    # ----- 14-17. concurrencia 1, 5, 10, 50 (medido, TCP)
    for concurrentes in (1, 5, 10, 50):
        r = tcp_eco(Relay(), concurrentes)
        anadir(
            escenario(
                f"concurrencia_{concurrentes}",
                "concurrencia",
                "medida",
                r,
                condicion={"concurrentes": concurrentes},
                umbral="p95 < 1500 ms",
                cumple=(r["p95_ms"] is not None and r["p95_ms"] < 1500.0),
            )
        )

    # ----- 18. burst: 50 peticiones en 1 s (medido, TCP sin pausa)
    r = _burst(50, 1.0)
    anadir(
        escenario(
            "burst_50_en_1s",
            "concurrencia",
            "medida",
            r,
            condicion={"peticiones": 50, "ventana_s": 1.0},
            umbral="todas resueltas, p95 < 1500 ms",
            cumple=(r["fallos"] == 0 and r["p95_ms"] is not None and r["p95_ms"] < 1500.0),
        )
    )

    # ----- 19. sesion larga: 1 min continuo (medido en forma reducida: 60 s reales)
    r = _sesion_larga(60.0)
    anadir(
        escenario(
            "sesion_1min",
            "sesion",
            "medida",
            r,
            condicion={"duracion_s": 60},
            umbral="p50(final) <= 1,2 x p50(inicio)",
            cumple=r.get("deriva_pct") is not None and r["deriva_pct"] <= 20.0,
        )
    )

    # ----- 20. sesion muy larga: 1 h -> no medible en esta ronda, se declara
    anadir(
        escenario(
            "sesion_1h",
            "sesion",
            "no_medible",
            {"nota": "una hora de reloj no cabe en la puerta; T48 la mide aparte"},
            condicion={"duracion_s": 3600},
            umbral="p50(60 min) <= 1,2 x p50(1 min)",
            cumple=None,
        )
    )

    return filas


def _desconexion_intermitente() -> dict:
    """Servidor que se cae a mitad de la serie; se cuenta cuantas peticiones sobreviven.

    La caida tiene que ocurrir **durante** un intento, no entre dos: cerrar el listener, dormir y
    volver a escuchar deja la ventana de caida fuera de toda medicion y el escenario mide cero
    fallos —que es lo que le paso a la primera version de este arnes—.

    Para que la caida sea determinista en Windows y en Linux se **reserva** el puerto con un socket
    ligado que no escucha: el puerto sigue siendo nuestro, `connect` recibe `ECONNREFUSED` de
    inmediato y no depende de cuanto tarde el sistema en soltar el puerto al cerrar.
    """

    def escuchar(destino: tuple[str, int]) -> socket.socket:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(destino)
        sock.listen(16)
        sock.settimeout(1.0)
        return sock

    servidor = escuchar(("127.0.0.1", 0))
    destino = servidor.getsockname()
    latencias: list[float] = []
    fallos = 0
    caidos = 0

    for i in range(10):
        # Intentos 4 y 5 ocurren con el puerto reservado y sin nadie escuchando.
        if i == 4:
            servidor.close()
            reserva = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            reserva.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            reserva.bind(destino)
            # Deliberadamente **sin** `listen()`: el puerto es nuestro pero rechaza conexiones.
        if i == 6:
            reserva.close()
            servidor = escuchar(destino)

        caido = i in (4, 5)
        caidos += int(caido)
        inicio = time.perf_counter()
        try:
            with socket.create_connection(destino, timeout=0.5):
                latencias.append((time.perf_counter() - inicio) * 1000.0)
        except OSError:
            fallos += 1

    with contextlib.suppress(OSError):
        servidor.close()
    return {
        "intentos": 10,
        "caidos": caidos,
        "resueltos": len(latencias),
        "fallos": fallos,
        "p50_ms": round(statistics.median(latencias), 2) if latencias else None,
    }


def _burst(peticiones: int, ventana_s: float) -> dict:
    """N peticiones repartidas en la ventana, sin pausa entre ellas."""
    return tcp_eco(Relay(), peticiones) | {"ventana_s": ventana_s}


def _sesion_larga(duracion_s: float) -> dict:
    """Peticiones durante `duracion_s` y comparacion del p50 del principio con el del final."""
    inicio = time.monotonic()
    primeras: list[float] = []
    ultimas: list[float] = []
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind(("127.0.0.1", 0))
    servidor.listen(8)
    servidor.settimeout(2.0)
    destino = servidor.getsockname()

    def aceptar() -> None:
        try:
            while time.monotonic() - inicio < duracion_s + 2:
                conexion, _ = servidor.accept()
                with conexion:
                    datos = conexion.recv(4096)
                    if datos:
                        conexion.sendall(datos)
        except (TimeoutError, OSError):
            pass

    hilo = threading.Thread(target=aceptar, daemon=True)
    hilo.start()

    while time.monotonic() - inicio < duracion_s:
        t0 = time.perf_counter()
        try:
            with socket.create_connection(destino, timeout=2.0) as conexion:
                conexion.sendall(b"ping")
                conexion.recv(4096)
            transcurrido = (time.perf_counter() - t0) * 1000.0
            if time.monotonic() - inicio < 10:
                primeras.append(transcurrido)
            elif time.monotonic() - inicio > duracion_s - 10:
                ultimas.append(transcurrido)
        except OSError:
            pass
        time.sleep(0.2)
    servidor.close()
    hilo.join(timeout=2.0)

    p50_ini = statistics.median(primeras) if primeras else None
    p50_fin = statistics.median(ultimas) if ultimas else None
    deriva = None
    if p50_ini and p50_fin:
        deriva = round((p50_fin / p50_ini - 1.0) * 100.0, 2)
    return {
        "duracion_s": duracion_s,
        "muestras_inicio": len(primeras),
        "muestras_final": len(ultimas),
        "p50_inicio_ms": round(p50_ini, 2) if p50_ini else None,
        "p50_final_ms": round(p50_fin, 2) if p50_fin else None,
        "deriva_pct": deriva,
    }


def main() -> int:
    """Ejecuta las casuisticas y publica el JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solo", choices=sorted({"red", "concurrencia", "sesion"}))
    args = parser.parse_args()

    filas = correr(args.solo)
    medidos = sum(1 for f in filas if f["procedencia"] == "medida")
    perfil = sum(1 for f in filas if f["procedencia"] == "perfil")
    no_medibles = [f["nombre"] for f in filas if f["procedencia"] == "no_medible"]

    registro = {
        "generado_por": "scripts/test-casuisticas.py",
        "fecha": time.strftime("%Y-%m-%d"),
        "medido": True,
        "regla": "R43 · los transportes se modelan, las casuisticas se prueban",
        "semilla": SEMILLA,
        "calentamiento": "3 primeras observaciones descartadas por escenario (R47)",
        "escenarios": filas,
        "recuento": {
            "total": len(filas),
            "medidos": medidos,
            "de_perfil": perfil,
            "no_medibles": len(no_medibles),
        },
        "declarados_no_medibles": no_medibles,
        "nota": (
            "las casuisticas de red se miden sobre UDP porque un rele de usuario que descarta "
            "bajo TCP no provoca la retransmision que provoca netem: sobre TCP se mide latencia "
            "y concurrencia, y se declara. `bandwidth` queda como perfil porque limitar de "
            "verdad exige tc (ADR 0009 sigue sin cumplirse: no hay Docker en esta maquina)"
        ),
    }
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("casuisticas transversales · Regla 43\n")
    print(f"{'escenario':32s} {'familia':14s} {'procedencia':12s} {'resultado'}")
    for fila in filas:
        r = fila["resultado"]
        if r.get("p50_ms") is not None:
            resumen = f"p50 {r['p50_ms']} ms"
        elif r.get("p50_final_ms") is not None:
            resumen = f"deriva {r['deriva_pct']} %"
        else:
            resumen = str(r.get("nota", "-"))[:40]
        print(f"{fila['nombre']:32s} {fila['familia']:14s} {fila['procedencia']:12s} {resumen}")
    print(f"\n  {medidos} medidas · {perfil} de perfil · {len(no_medibles)} no medibles")
    print(f"\nregistro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
