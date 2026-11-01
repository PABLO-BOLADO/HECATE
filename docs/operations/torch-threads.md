# `torch` con todos los nucleos: el defecto, el arreglo y la sorpresa

> Ticket 2 del prompt 62. La premisa era **parcialmente falsa** —las variables de entorno ya estaban
> desde `b17fa37`— pero faltaban dos piezas: la API autoritativa y un `conftest.py` que **no existia**.

## Que habia y que faltaba

```text
$ git grep -rn "set_num_threads" -- python/ scripts/ tests/
scripts/audit-ncm-recovery.py:258:  torch.set_num_threads(max(1, torch.get_num_threads()))
```

Un solo uso, en un script de auditoria que se pone **el mismo valor que ya tenia**. Es decir: el
repositorio no limitaba los hilos de `torch` en ningun sitio relevante.

Lo que si habia, de `b17fa37`, eran las variables de entorno en el arranque del sidecar:

```python
for _variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_variable, "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
```

Funciona **solo si `torch` las lee al importarse**. Cuando pytest ya importo `torch` por otro test —o
cuando el modulo de Python importa `torch` antes de que corra el codigo del sidecar— la variable
llega tarde y no hace nada.

## La premisa que no se sostiene

El ticket dice «en cualquier `conftest.py` que importe `torch`». **No habia `conftest.py` en el
repositorio.** Ni en `tests/python/` ni en la raiz. Eso hace el arreglo mas necesario, no menos: cada
`pytest` cargaba los modelos con todos los nucleos y competia consigo mismo.

## El arreglo, en dos piezas

### 1. La API autoritativa, en el arranque del sidecar

```python
import torch as _torch

_torch.set_num_threads(1)
with contextlib.suppress(RuntimeError):
    _torch.set_num_interop_threads(1)
del _torch
```

`set_num_interop_threads` va con `suppress` porque exige llamarse **antes** del primer trabajo
paralelo y lanza `RuntimeError` si algo lo arranco antes. El intra-op, que es el que se come la
maquina, se limita igual.

### 2. `tests/python/conftest.py`, que no existia

Limita las variables de entorno y llama a `set_num_threads(1)`, importando `torch` dentro de la
funcion para no cobrar el coste en los tests que no lo necesitan.

## La medicion: dos cargas reales, un test de red

Un proceso Python embebiendo 800 textos mientras corre
`cargo test -p mesh-worker-net --test network_emulation el_transporte_udp`, que mide latencia de
reloj y tasa de entrega sobre UDP con perdida inyectada.

| | hilos de `torch` | 800 textos | media de las notas | **test de red** |
| --- | --- | --- | --- | --- |
| A: defecto | **16** | 6,84 s | 0,8469 | **24,38 s** |
| B: con `conftest.py` | **1** | **6,65 s** | 0,8469 | **17,20 s** |

Tres cosas que hay que leer de esa tabla.

**El test de red baja un 29,5 %** (24,38 s -> 17,20 s). Es el criterio del ticket: la mediana no
puede superar el 130 % del baseline, y baja.

**La precision es identica hasta el ultimo decimal**: media 0,8469 en los dos modos. El criterio de
detencion del ticket («si el hilo unico baja la precision >0,5 puntos») no se acerca.

**Y con un hilo el trabajo va mas rapido, no mas lento**: 6,65 s frente a 6,84 s. Repartir 800 textos
cortos entre 16 hilos cuesta mas en coordinacion de lo que ahorra en paralelismo. Es el mismo patron
que ya se midio en el prompt 61 con el lote pequeno del test de parafrasis (14,09 s -> 6,71 s).

## El puerto de la correlacion destructiva

El defecto no estaba en el codigo bajo prueba. Estaba en que **el instrumento y lo instrumentado
competian por el mismo recurso**, y el instrumento media esa competencia como si fuera la señal. Un
test que mide tiempo y corre junto a veinte hilos de algebra lineal mide la contencion.

## Criterios

| criterio del ticket | resultado |
| --- | --- |
| la mediana de `mesh-worker-net` no supera el 130 % del baseline | **cumple**: 24,38 -> 17,20 s |
| el hilo unico no baja la precision >0,5 puntos | **cumple**: 0,8469 en los dos modos |
| sin dependencias nuevas | **cumple**: `contextlib` y `os` de la biblioteca estandar |
