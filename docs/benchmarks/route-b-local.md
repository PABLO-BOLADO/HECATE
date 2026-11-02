# Vía B · dos nodos locales — **el tejido funciona**, con tres defectos encontrados

> Tickets 7–12 del prompt 68. El prompt 67 cerró la vía B con «no medido: sin dos nodos». **No era
> cierto**: el código existe, arranca dos procesos reales y enruta entre ellos. Lo que faltaba era
> ejecutarlo —y poder ejecutarlo.

## 1 · La vía B no estaba sin construir: estaba rota y nadie lo sabía

```console
$ git grep -ln "ingress-seed" -- scripts/
scripts/test-swarm.ps1
$ grep -c "test-swarm" scripts/verify.sh
0
```

`scripts/test-swarm.ps1` arranca **dos `hecate-node serve`** con `--listen` distintos, los une por
`--ingress-seed`, y comprueba que el ingress enruta a expertos locales y remotos. Es la vía B entera,
escrita.

Y **no se podía ejecutar**. Tres defectos, cada uno suficiente para que el script no hiciera nada:

| # | defecto | síntoma | por qué nadie se enteró |
| :-: | --- | --- | --- |
| 1 | un `—` (U+2014) en la línea 51 | `Falta la cadena en el terminador` y el parser da el fichero por roto | **no está en `verify.sh`**: un script que nunca se ejecuta no se rompe, se queda roto |
| 2 | el binario se buscaba en `<repo>/target/release` | `falta el binario` en cualquier máquina que respete `CARGO_TARGET_DIR` | el proyecto **exige** `CARGO_TARGET_DIR` fuera del árbol; el script invitaba a compilarlo donde no va |
| 3 | 2 ficheros más con el mismo `—` | `measure-host-guarantee.ps1` y `soak-test.ps1`, también rotos | nadie los había ejecutado tampoco |

Los tres arreglados. El primero y el tercero con la misma regla: **lo que el terminal no puede
imprimir no se escribe en un `.ps1`**.

## 2 · El resultado: 11 comprobaciones, 0 fallos

```console
$ powershell -NoProfile -ExecutionPolicy Bypass -File scripts/test-swarm.ps1
arrancando nodo B (ncm-code, ingress en 18081)
arrancando nodo A (ncm-chat, ingress en 18080, semilla hacia B)

  . el ingress de B abre
  . el ingress de A abre

caso 1 · A pide un modelo que si sirve
  . no se reenvia
  . lo atiende A
  . devuelve texto

caso 2 · A pide un modelo que solo sirve B
  . se reenvia
  . lo atiende B
  . el experto es el remoto
  . devuelve texto

caso 3 · un modelo que no existe en ningun nodo
  . devuelve 404

caso 4 · prompt vacio
  . devuelve 400

OK: 11 comprobaciones, 0 fallos
el ingress enruta a expertos locales y remotos con procesos reales
```

Dos procesos, descubrimiento por semilla, reenvío entre nodos, y los dos casos de error correctos.
**La vía B existe.** Lo que no existe todavía es la **medición de latencia de inferencia**.

## 3 · La latencia que sí se puede medir, y la que no

Con `--mock-backend` no hay inferencia: el backend responde al instante. Así que lo que se mide es
**el overhead de la coordinación**, que es exactamente el coste que añade el tejido y no depende del
modelo.

40 peticiones locales y 40 reenviadas al nodo B, en la misma sesión (regla 3: A/B intercalado):

| ruta | p50 | p95 |
| --- | ---: | ---: |
| local (servida por A) | **0,8 ms** | 2,2 ms |
| reenviada (servida por B) | **1,3 ms** | 22,1 ms |
| **overhead del tejido** | **+0,5 ms** | **+19,9 ms** |

**El overhead del tejido es 0,5 ms de p50.** Sobre los 2859 ms de latencia de inferencia real que mide
`metrica_27`, eso es el **0,017 %**. Conclusión: si dos nodos pudieran repartir inferencia real, **el
coste de coordinación no sería el obstáculo**.

Lo que **no** se puede medir con este instrumento es el objetivo de la vía B (`p50 ≤ 1430 ms`): eso es
latencia de **inferencia**, y con `--mock-backend` no hay ninguna. Haría falta dos `llama-server`
reales, uno por nodo.

## 4 · El veredicto de la vía B

| condición | estado |
| --- | --- |
| dos procesos reales que se descubren | **sí**, 11 comprobaciones |
| reenvío de trabajo entre nodos | **sí**, caso 2 |
| overhead de coordinación medido | **sí: +0,5 ms p50 / +19,9 ms p95** |
| `p50 ≤ 1430 ms` de **inferencia** con dos nodos | **no medido**: exige dos backends reales |

**La vía B no cumple el objetivo de la Regla 17**, y ya no se puede decir que «no se intentó». Lo que
queda escrito es qué falta exactamente: dos `llama-server` reales, uno por nodo. Es un ticket, no un
presupuesto.

## 5 · Lo que este documento NO dice

- **No dice que el paralelismo acelere nada.** Dice que la coordinación cuesta 0,5 ms, que es la
  condición **necesaria** para que el paralelismo pueda acelerar algo, no la suficiente.
- **No cuenta el mock como medición de inferencia.** Sería el error que la regla 10 prohíbe.
- **No usa `mesh-net-emulator`** (ticket 13): es laboratorio, y su latencia simulada no es un
  resultado de hardware (regla 15).
- **No declara cumplida la vía B** por tener el tejido funcionando. El tejido es el medio; el objetivo
  es una latencia, y esa no se ha medido.

## Reproducir

```bash
export CARGO_TARGET_DIR=…                       # el script ya lo respeta
cargo build --release -p hecate_node
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/test-swarm.ps1
```

Y el gate que impide que un `.ps1` vuelva a quedarse roto en silencio:

```bash
python -m pytest tests/python/test_scripts_powershell.py -q   # 8 tests
```
