# Matriz de portabilidad

Seis perfiles sintéticos, evaluados con el modelo de coste de `mesh-profiler`. **Ninguno se ha
medido en hardware**: son perfiles declarados con números plausibles, y sirven para comprobar que
el sistema produce respuestas coherentes fuera del equipo donde se desarrolló, no para afirmar qué
rendimiento tiene una máquina concreta.

La tabla se regenera con:

```bash
cargo run -p mesh_profiler --example portability
```

No se copia a mano. Si el modelo de coste cambia, la tabla cambia con él.

## Perfiles

| perfil | silicio | memoria acelerador | RAM | ancho de banda | GFLOP/s | hilos |
| --- | --- | --- | --- | --- | --- | --- |
| `gpu-discreta-grande` | discreta | 48 GB | 64 GB | 900 GB/s | 1200 | 16 |
| `gpu-discreta-media` | discreta | 16 GB | 64 GB | 450 GB/s | 600 | 16 |
| `gpu-integrada-compartida` | integrada | 8 GB | 32 GB | 90 GB/s | 200 | 12 |
| `npu-de-borde` | NPU | — | 8 GB | 50 GB/s | 300 | 4 |
| `cpu-de-portatil` | CPU | — | 16 GB | 50 GB/s | 120 | 8 |
| `cpu-de-servidor` | CPU | — | 512 GB | 200 GB/s | 800 | 64 |

## Rendimiento previsto con un modelo de 7 B en `int4` y 2048 tokens de contexto

| perfil | memoria usable | TPOT (ms) | tok/s | recurso limitante | reparto de operadores |
| --- | --- | --- | --- | --- | --- |
| `gpu-discreta-grande` | 48.0 GB | 14.09 | 71.0 | cómputo | 3/3 en acelerador |
| `gpu-discreta-media` | 16.0 GB | 26.90 | 37.2 | cómputo | 3/3 en acelerador |
| `gpu-integrada-compartida` | 16.0 GB | 77.49 | 12.9 | cómputo | 3/3 en acelerador |
| `npu-de-borde` | 4.0 GB | 75.53 | 13.2 | memoria | 3/3 en acelerador |
| `cpu-de-portatil` | 8.0 GB | 128.15 | 7.8 | cómputo | 0/3 en acelerador |
| `cpu-de-servidor` | 256.0 GB | 19.28 | 51.9 | cómputo | 0/3 en acelerador |

Dos cosas que la tabla dice y conviene no pasar por alto:

- La GPU **integrada** declara 8 GB, pero el modelo sólo le concede 16 GB de memoria usable porque
  su memoria es la del sistema y se reparte al 50 %. Es la diferencia entre «tiene 8 GB» y «puede
  usar 16 GB sin quedarse sin RAM», y la política está en `HardwareAbstraction::usable_memory_gb`.
- Un **CPU de servidor** con 800 GFLOP/s y 200 GB/s predice más tok/s que una GPU integrada. No es
  un error: a 7 B en `int4`, el trabajo por token es pequeño y una CPU ancha con memoria rápida
  compite de verdad. Lo que no puede es cargar modelos grandes, y por eso la matriz publica también
  la memoria usable.

## Contraste entre los dos modelos de coste

`mesh-profiler` tiene dos: el predictor (`latency_predictor`, un tejado agregado) y el simulador
por operador (`silicon_blocks`). Se contrastan entre sí con el mismo perfil y la misma forma de
modelo:

| perfil | TPOT predicho (ms) | TPOT simulado (ms) | error |
| --- | --- | --- | --- |
| `gpu-discreta-grande` | 14.09 | 15.02 | 6.2 % |
| `gpu-discreta-media` | 26.90 | 28.12 | 4.3 % |
| `gpu-integrada-compartida` | 77.49 | 80.51 | 3.7 % |
| `npu-de-borde` | 75.53 | 88.66 | 14.8 % |
| `cpu-de-portatil` | 128.15 | 133.96 | 4.3 % |
| `cpu-de-servidor` | 19.28 | 21.90 | 12.0 % |

Máximo **14,8 %**, dentro del 20 % que pedía la fase.

### Qué demuestra este número y qué no

**No** demuestra que el predictor acierte en un equipo real. Los dos modelos codifican la misma
física —tejado de cómputo y memoria— a distinto nivel de detalle, así que coincidir era lo
esperable; si hubieran discrepado un 200 %, el que estaría mal sería el código, no el hardware.

Lo que sí demuestra:

1. Los dos modelos son **internamente consistentes**, y por tanto el reparto de operadores y la
   selección de backend pueden apoyarse en cualquiera de los dos.
2. Las diferencias residuales son explicables: el mayor error (NPU, 14,8 %) aparece en el único
   perfil limitado por memoria, donde el término de atención y el coste de lanzamiento pesan
   distinto en cada modelo.

Para sustituir esta comprobación por una validación real hacen falta las tres máquinas y un modelo
cargado en cada una. No hay acceso a ellas, y por eso la cifra se publica con esta advertencia al
lado en lugar de como precisión del predictor.
