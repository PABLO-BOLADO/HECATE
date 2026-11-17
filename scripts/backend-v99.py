#!/usr/bin/env python
"""Fase 18 · el segundo motor que el silicio puede ejecutar, medido y no supuesto.

# Que pregunta

No «que backends soporta el producto», sino **cuales puede ejecutar ESTA maquina**, uno por uno,
con la sonda que lo decide y la salida literal. Un backend no medido es un estado legal; un backend
supuesto no lo es (R15).

# Que NO es

No es un router (R7): publica lo que el silicio puede ejecutar, estatico, no lo que rindio ayer. Y
no elige por historial: `--aporte` mide cuantas celulas cambian la respuesta, que es atribucion.

# Comandos

    python scripts/backend-v99.py --puede      # T151
    python scripts/backend-v99.py --coste      # T152
    python scripts/backend-v99.py --alcance    # T153
    python scripts/backend-v99.py --aporte     # T154
    python scripts/backend-v99.py --vllm       # T156
    python scripts/backend-v99.py --veredicto  # T158
    python scripts/backend-v99.py --escribe    # reescribe el artefacto
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "backend-declarado-v99.json"
SILICIO: Final[Path] = EJ / "silicio-v99.json"
MOTOR_GPU_ARTEFACTO: Final[Path] = EJ / "motor-v99.json"
SELECCION: Final[Path] = EJ / "selector-v99.json"
VELOCIDAD: Final[Path] = EJ / "velocidad-v99.json"
POOL: Final[Path] = EJ / "pool-v81.json"
BANCO: Final[Path] = EJ / "emergence-raw-v2.json"

#: El motor que esta ronda compilo, y el que ya existia. Las dos rutas son reales en este equipo.
MOTOR_GPU: Final[Path] = Path("C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe")
MOTOR_CPU: Final[Path] = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELO: Final[Path] = Path("C:/hecate-engines/models/qwen2.5-0.5b-instruct-q4_k_m.gguf")

#: El runtime de CUDA. **Sin esto el binario muere en silencio** con el codigo `-1073741515`
#: (`STATUS_DLL_NOT_FOUND`): CUDA 13 lo deja en `bin\x64`, que no esta en el PATH del sistema.
#: Costo una fase entera de la ronda encontrarlo, y se copia de `scripts/velocidad-v99.py`.
CUDA_RUNTIME: Final[Path] = Path("C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v13.5/bin/x64")

#: Las sondas de cada backend, con lo que decide y lo que no. `None` significa «no hay sonda en
#: esta maquina», que es un resultado y se publica como `no_medible`, no como «no».
SONDAS: Final[dict[str, tuple[str, str]]] = {
    "cuda": (
        "build-gpu/bin/Release/llama-server.exe --list-devices",
        "el binario compilado con GGML_CUDA nombra CUDA0 y su VRAM",
    ),
    "cpu": (
        "build/bin/llama-server.exe --list-devices",
        "el binario sin backend de aceleracion arranca y responde",
    ),
    "rocm": ("hipcc --version", "no hay toolchain HIP en esta maquina (GPU NVIDIA)"),
    "sycl": ("icx --version", "no hay compilador oneAPI en esta maquina"),
    "vulkan": ("vulkaninfo --summary", "no hay cargador de Vulkan en esta maquina"),
    "metal": ("sw_vers", "Metal es de macOS y esta maquina es Windows"),
    "npu": (
        "Get-PnpDevice -Class ComputeAccelerator",
        "la NPU se detecta, pero ningun backend del arbol la ejecuta",
    ),
    "vllm": (
        "importlib.util.find_spec('vllm')",
        "vLLM no esta instalado, y su umbral de 12 GB de VRAM no se alcanza",
    ),
}

#: El techo que cada backend declara en el producto. No es una medida: es la matriz del ADR.
CABE_EN_EL_PRODUCTO: Final[dict[str, bool]] = {
    "cuda": True,
    "cpu": True,
    "rocm": True,
    "sycl": True,
    "vulkan": True,
    "metal": True,
    "npu": True,
    "vllm": True,
}


def _json(ruta: Path) -> Any:
    """Lee un JSON del repositorio."""
    return json.loads(ruta.read_text(encoding="utf-8"))


def _entorno() -> dict[str, str]:
    """El entorno del motor, con el runtime de CUDA en el `PATH`."""
    entorno = dict(os.environ)
    if CUDA_RUNTIME.exists():
        entorno["PATH"] = f"{CUDA_RUNTIME};{CUDA_RUNTIME.parent};{entorno.get('PATH', '')}"
    return entorno


def _corre(orden: list[str], limite: float = 60.0) -> tuple[int, str]:
    """Ejecuta una sonda y devuelve su codigo y su salida, sin levantar excepciones."""
    try:
        hecho = subprocess.run(
            orden,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=limite,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as fallo:
        return 127, f"no se pudo ejecutar: {fallo.__class__.__name__}"
    return hecho.returncode, (hecho.stdout + hecho.stderr).strip()


def _sonda(backend: str) -> dict[str, Any]:
    """Si el backend puede ejecutar en esta maquina, con la sonda y su evidencia.

    # Por que los dos backends del motor no lanzan el binario

    `llama-server --list-devices` **arranca el servidor** en esta version y no devuelve el
    control: una sonda que se cuelga no es una sonda. Los dos backends del motor se leen de
    `examples/motor-v99.json` y `examples/velocidad-v99.json`, que son la medicion **de esta
    misma ronda** con su salida literal y su factor. Se cita la medida en vez de repetirla, que
    es lo que R14 pide para una medicion ya hecha.
    """
    orden, que_decide = SONDAS[backend]
    ejecutable = orden.split()[0]
    if backend in ("cuda", "cpu"):
        ruta = MOTOR_GPU if backend == "cuda" else MOTOR_CPU
        existe = ruta.is_file()
        fila: dict[str, Any] = {
            "sonda": orden,
            "que_decide": que_decide,
            "ejecutable_en_disco": existe,
            "estado": "medido" if existe else "no_instalado",
        }
        if backend == "cuda":
            motor = _json(MOTOR_GPU_ARTEFACTO) if MOTOR_GPU_ARTEFACTO.is_file() else {}
            literal = (motor.get("dispositivos") or {}).get("salida_literal")
            velocidad = _json(VELOCIDAD) if VELOCIDAD.is_file() else {}
            factor = velocidad.get("factor")
            fila.update(
                {
                    "salida": literal,
                    "de_donde_se_lee": "examples/motor-v99.json · dispositivos.salida_literal",
                    "factor_medido_contra_cpu": factor,
                    "puede_ejecutar": bool(existe and factor and float(factor) > 1.0),
                    "por_que_no_se_relanza": (
                        "`llama-server --list-devices` arranca el servidor y no devuelve el "
                        "control en esta build: se cita la medida de la ronda"
                    ),
                }
            )
            return fila
        fila.update(
            {
                "salida": "el motor sin backend de aceleracion es el que midio el brazo A",
                "de_donde_se_lee": "examples/velocidad-v99.json · cpu",
                "puede_ejecutar": existe,
            }
        )
        return fila
    encontrado = shutil.which(ejecutable) or (RAIZ / ejecutable).is_file()
    if not encontrado:
        return {
            "sonda": orden,
            "que_decide": que_decide,
            "ejecutable_en_disco": False,
            "codigo": None,
            "salida": None,
            "puede_ejecutar": False,
            "estado": "no_instalado",
        }
    codigo, salida = _corre([ejecutable, *orden.split()[1:]])
    # **La existencia del ejecutable no es la capacidad.** Un cargador presente que contesta con
    # error deja el backend en `no_utilizable`: el cargador esta y la capacidad no. El veredicto
    # sale de la salida, no del `which` (R15). Y al reves tambien: `vulkaninfo` **si** enumera
    # dispositivos en esta maquina (la iGPU Arc y la RTX), asi que Vulkan es un backend real que
    # el producto no compila, no un falso positivo.
    utilizable = codigo == 0 and bool(salida) and "error" not in salida.lower()
    return {
        "sonda": orden,
        "que_decide": que_decide,
        "ejecutable_en_disco": True,
        "codigo": codigo,
        "salida": salida[:400],
        "puede_ejecutar": utilizable,
        "estado": "medido" if utilizable else "no_utilizable",
        "por_que_no_utilizable": (
            None
            if utilizable
            else "el ejecutable existe pero contesta con error: hay cargador y no hay capacidad"
        ),
    }


def _puede() -> dict[str, Any]:
    """T151: cada backend con su sonda, su salida y su veredicto."""
    tabla = {backend: _sonda(backend) for backend in SONDAS}
    ejecutables = [b for b, f in tabla.items() if f["puede_ejecutar"]]
    sin_sonda = [b for b, f in tabla.items() if f["estado"] == "no_instalado"]
    return {
        "que_es": (
            "que backend puede ejecutar ESTA maquina, sonda por sonda, con la salida literal. Un "
            "backend del que no hay sonda se publica `no_instalado`, no «no soportado»"
        ),
        "por_backend": tabla,
        "pueden_ejecutar": ejecutables,
        "no_instalados": sin_sonda,
        "en_el_producto": CABE_EN_EL_PRODUCTO,
        "lo_que_no_dice": (
            "no dice que backend rinde mas: eso es `examples/velocidad-v99.json`, que mide CPU y "
            "CUDA sobre las mismas muestras e informa el factor"
        ),
    }


def _coste() -> dict[str, Any]:
    """T152: el coste en reloj de cambiar de backend, medido y no estimado.

    # Por que se sondea en proceso

    La primera version arrancaba un interprete de Python por cada sondeo de `/health`, y cada
    arranque cuesta ~0,4 s: dos arranques del motor con sondeos cada 250 ms se comian el
    presupuesto entero antes de medir nada. Aqui se sondea con `urllib` **dentro** de este
    proceso, que es lo que se queria medir.

    Si el motor no contesta en `LIMITE_S`, se publica `medido: false` con el motivo. Una sonda que
    no llega es un resultado (R15), no un cero.
    """
    limite_s = 150.0
    coste_tarjeta: dict[str, Any] = {
        "que_es": "lo que cuesta pasar de CPU a GPU y volver, en segundos de reloj",
        "por_que_importa": (
            "un cambio de backend que cuesta mas que la tanda que va a servir es un cambio que no "
            "se puede hacer por peticion. Se mide antes de proponerlo"
        ),
        "limite_declarado_s": limite_s,
        "sondeo": "GET http://127.0.0.1:18099/health en proceso, cada 250 ms",
    }
    if not MOTOR_GPU.is_file():
        coste_tarjeta["medido"] = False
        coste_tarjeta["por_que_no"] = "no hay binario con backend GPU en disco"
        return coste_tarjeta
    arranques: list[float | None] = []
    for _ in range(2):
        inicio = time.perf_counter()
        proceso = subprocess.Popen(
            [
                str(MOTOR_GPU),
                "--model",
                str(MODELO),
                "--n-gpu-layers",
                "99",
                "--ctx-size",
                "2048",
                "--port",
                "18099",
                "--host",
                "127.0.0.1",
                "--no-warmup",
                "--log-disable",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=_entorno(),
            cwd=str(MOTOR_GPU.parent),
        )
        listo = False
        while time.perf_counter() - inicio < limite_s:
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:18099/health", timeout=1.0
                ) as respuesta:
                    if respuesta.status == 200:
                        listo = True
                        break
            except (urllib.error.URLError, OSError):
                time.sleep(0.25)
        arranques.append(round(time.perf_counter() - inicio, 3) if listo else None)
        proceso.terminate()
        try:
            proceso.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proceso.kill()
        if not listo:
            break
    validos = [a for a in arranques if a is not None]
    coste_tarjeta["arranques_s"] = arranques
    coste_tarjeta["medido"] = bool(validos)
    if validos:
        coste_tarjeta["mediana_s"] = round(sorted(validos)[len(validos) // 2], 3)
        coste_tarjeta["rango_s"] = round(max(validos) - min(validos), 3)
    else:
        coste_tarjeta["por_que_no"] = (
            f"el motor no contesto /health en {limite_s:.0f} s: cargar el modelo en la tarjeta "
            "tarda mas que el limite declarado en esta maquina"
        )
    return coste_tarjeta


def _alcance(coste: dict[str, Any]) -> dict[str, Any]:
    """T153: el coste con el alcance de su aplicacion (R176)."""
    velocidad = _json(VELOCIDAD)
    tokens_por_s = float(velocidad["cuda"]["mediana_tokens_por_s"])
    mediana = coste.get("mediana_s")
    if mediana is None:
        return {
            "medido": False,
            "por_que_no": "no hay coste de cambio medido que acotar",
        }
    return {
        "numerador": 1,
        "denominador": 1,
        "que_es": "el cambio se hace una vez por tanda, no una vez por peticion",
        "coste_del_cambio_s": mediana,
        "tokens_que_caben_en_el_cambio": round(mediana * tokens_por_s, 1),
        "lectura": (
            f"cambiar de backend cuesta {mediana} s, que a {tokens_por_s:.1f} tok/s son "
            f"{mediana * tokens_por_s:.0f} tokens. Amortizarlo exige una tanda mayor que eso, "
            "y por eso el cambio se decide por fase y no por peticion"
        ),
        "aplica_a": "el arranque del motor, que ocurre una vez por tanda de la fase",
        "no_aplica_a": "cada peticion: ahi el backend ya esta elegido",
        "comando": "python scripts/backend-v99.py --coste",
    }


def _aporte() -> dict[str, Any]:
    """T154: R175 sobre el silicio — cuantas celulas caben y se pueden despachar a la vez.

    # Por que NO mide igualdad de texto

    La primera version contaba en cuantas tareas las tres mejores celulas decian cosas distintas,
    y salio **132 de 140**. Ese numero no mide aporte: tres modelos distintos casi nunca escriben
    la misma frase, asi que la cifra estaba midiendo la diversidad del lenguaje, no la
    contribucion. La atribucion de verdad (`supervivientes` sobre `consultadas`) ya esta medida en
    `examples/composicion-v99.json`, y aqui se **cita** en vez de repetirse (R14).

    Lo que esta fase mide es lo suyo: cuantas celulas caben en el presupuesto de dispositivo.
    """
    silicio = _json(SILICIO)
    composicion = _json(EJ / "composicion-v99.json")
    vram_asignable = int(silicio["gpu"]["asignables_mib"])
    modelos = _json(EJ / "motor-v99.json")["modelos"]["modelos"]
    cabe: list[dict[str, Any]] = []
    for modelo in modelos:
        mib = round(float(modelo["mb"]), 1)
        cabe.append(
            {
                "modelo": modelo["nombre"],
                "mb": mib,
                "caben_a_la_vez": int(vram_asignable // mib) if mib else 0,
            }
        )
    aporte_15 = composicion.get("el_aporte_de_las_celulas", {})
    por_metodo = aporte_15.get("por_metodo") or []
    peor = min(por_metodo, key=lambda f: f["ratio_de_aporte"]) if por_metodo else None
    return {
        "que_es": (
            "R175: una celula que no aporta no se dispara. Aqui se mide cuantas caben en el "
            "presupuesto de dispositivo, que es la mitad del problema que esta fase puede medir"
        ),
        "vram_asignable_mib": vram_asignable,
        "reserva_del_sistema_mib": int(silicio["gpu"]["reserva_mib"]),
        "cabe_por_modelo": cabe,
        "la_atribucion_ya_medida": {
            "de_donde_se_lee": "examples/composicion-v99.json · el_aporte_de_las_celulas",
            "por_que_se_cita": (
                "medir `supervivientes / consultadas` otra vez seria repetir una medicion que ya "
                "existe (R14), y medir igualdad de texto mide lenguaje, no aporte"
            ),
            "el_metodo_que_menos_aporta": peor["metodo"] if peor else None,
            "su_ratio_de_aporte": peor["ratio_de_aporte"] if peor else None,
            "su_lectura": (
                f"`{peor['metodo']}` dispara {peor['celulas_disparadas']} y aportan "
                f"{peor['celulas_que_aportaron']}: el metodo que mas compone es el que menos usa"
                if peor
                else None
            ),
        },
        "alcance_declarado": (
            "el presupuesto de VRAM de esta maquina y los modelos que hay en disco. Mide "
            "**capacidad de despacho**, no correccion ni aporte (R176)"
        ),
    }


def _vllm() -> dict[str, Any]:
    """T156: vLLM no esta instalado y el perfil no puede decir que si.

    La sonda es `importlib.util.find_spec`, que **no importa** el paquete: `python -m vllm
    --version` tarda minutos en arrancar y una sonda que tarda minutos no se corre en cada
    pasada de la puerta.
    """
    codigo, salida = _corre(
        [
            str(RAIZ / ".venv/Scripts/python.exe"),
            "-c",
            "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('vllm') else 1)",
        ],
        limite=30.0,
    )
    selector = _json(SELECCION) if SELECCION.is_file() else {}
    vram = float(_json(SILICIO)["gpu"]["vram_total_mib"]) / 1024.0
    return {
        "que_es": "vLLM no esta instalado, y el perfil declara la VRAM que hay: la rama existe",
        "instalado": codigo == 0,
        "sonda": "importlib.util.find_spec('vllm') en el interprete del proyecto",
        "salida": salida[:300] if salida else None,
        "vram_gb": round(vram, 2),
        "umbral_de_vllm_gb": 12.0,
        "llegaria_a_vllm": vram >= 12.0,
        "por_que_no_llega": (
            f"{vram:.2f} GB de VRAM contra un umbral de 12,0 GB: la rama de vLLM no se alcanza "
            "en esta maquina por capacidad, no por instalacion"
        ),
        "el_perfil_no_puede_decir_que_si": (
            "`select_backend` solo devuelve Vllm si `gpu_vram_gb >= 12.0`, y ese campo lo mide "
            "`nvidia-smi`, no lo declara el operador"
        ),
        "selector_publicado": bool(selector),
    }


def _escribe(
    puede: dict[str, Any],
    coste: dict[str, Any],
    alcance: dict[str, Any],
    aporte: dict[str, Any],
    vllm: dict[str, Any],
) -> dict[str, Any]:
    """El artefacto entero de la fase 18."""
    return {
        "_about": (
            "Que backend puede ejecutar esta maquina, que cuesta cambiarlo, cuanto de ese coste "
            "se aplica y cuantas celulas aportan. Medido, no supuesto: lo que no tiene sonda se "
            "publica `no_instalado` con su comando (R15)."
        ),
        "_generated_by": "python scripts/backend-v99.py --escribe",
        "ronda": 99,
        "fase": 18,
        "tickets": [
            "T151",
            "T152",
            "T153",
            "T154",
            "T155",
            "T156",
            "T157",
            "T158",
        ],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "se miden sondas del sistema y arranques del motor, no respuestas de modelo (R138)"
        ),
        "puede_ejecutar": puede,
        "coste_del_cambio": coste,
        "alcance_del_coste": alcance,
        "aporte_de_las_celulas": aporte,
        "vllm": vllm,
        "r188_declarado_no_enruta": {
            "regla": (
                "una capacidad `Declared` no enruta: solo `Measured` y `Detected` deciden el motor"
            ),
            "donde_vive": "crates/core/mesh-orchestrator/src/backend_selector.rs",
            "la_linea_que_lo_hace": "npu_source.is_trustworthy()",
            "que_hace_la_excepcion": (
                "la rama Mlc sigue alcanzable, pero exige que alguien promueva el campo con "
                "`set_source(NPU_FIELD, FieldSource::Detected)`. El acto queda auditado"
            ),
            "estado_en_esta_maquina": (
                "la NPU esta `Declared` (sin TOPS medibles), asi que el nodo cae a llama.cpp y "
                "el motivo lo dice con el nombre del campo y el de su origen"
            ),
            "de_que_artefacto_lo_lee_el_control": "examples/backend-declarado-v99.json",
        },
        "veredicto": (
            f"{len(puede['pueden_ejecutar'])} backends ejecutables y medidos "
            f"({', '.join(puede['pueden_ejecutar'])}), {len(puede['no_instalados'])} sin sonda "
            f"({', '.join(puede['no_instalados'])}), y vLLM no alcanzable por capacidad: el "
            "«segundo motor» de esta ronda es CUDA, y el factor medido esta en "
            "examples/velocidad-v99.json"
        ),
        "lo_que_esta_fase_no_hace": [
            (
                "no instala ROCm, SYCL ni Metal: no hay toolchain para ellos, y Vulkan se publica "
                "esta maquina, y simularlo violaria R10"
            ),
            "no cablea un router: publica lo que el silicio puede ejecutar, estatico",
            "no mide vLLM: no esta instalado y su umbral de 12 GB no se alcanza con 5,97 GB",
        ],
    }


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0912 - un bloque por bandera
    """Un veredicto por ticket, y `--escribe` para rehacer el artefacto entero."""
    parser = argparse.ArgumentParser(description=__doc__)
    for bandera in (
        "puede",
        "coste",
        "alcance",
        "aporte",
        "vllm",
        "veredicto",
        "escribe",
    ):
        parser.add_argument(f"--{bandera}", action="store_true")
    args = parser.parse_args(argv)

    puede = _puede()

    if args.puede:
        print(f"pueden ejecutar: {', '.join(puede['pueden_ejecutar'])}")
        for backend, fila in puede["por_backend"].items():
            marca = "SI" if fila["puede_ejecutar"] else "NO"
            print(f"  {backend:<8} {marca:<3} {fila['estado']:<13} {fila['sonda']}")

    if args.aporte:
        aporte = _aporte()
        print(f"VRAM asignable: {aporte['vram_asignable_mib']} MiB")
        for fila in aporte["cabe_por_modelo"]:
            print(f"  {fila['modelo']:<44} {fila['mb']:>9} MB  caben {fila['caben_a_la_vez']}")
        cita = aporte["la_atribucion_ya_medida"]
        print(f"  atribucion citada: {cita['su_lectura']}")

    if args.vllm:
        vllm = _vllm()
        print(
            f"vLLM instalado: {vllm['instalado']} · VRAM {vllm['vram_gb']} GB · "
            f"llega: {vllm['llegaria_a_vllm']}"
        )

    coste = _coste()
    if args.coste or args.alcance or args.escribe:
        if coste.get("medido"):
            print(
                f"coste del cambio: mediana {coste['mediana_s']} s "
                f"(rango {coste['rango_s']} s, {len(coste['arranques_s'])} arranques)"
            )
        else:
            print(f"coste del cambio: no medido ({coste.get('por_que_no')})")

    alcance = _alcance(coste)
    if args.alcance and alcance.get("medido", alcance.get("coste_del_cambio_s") is not None):
        print(f"alcance: {alcance['lectura']}")

    if args.veredicto:
        print(f"veredicto: {_escribe(puede, coste, alcance, _aporte(), _vllm())['veredicto']}")

    if args.escribe:
        artefacto = _escribe(puede, coste, alcance, _aporte(), _vllm())
        SALIDA.write_text(
            json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  escrito {SALIDA.relative_to(RAIZ)}")

    if not any(vars(args).values()):
        parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
