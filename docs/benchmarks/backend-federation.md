# Federación de motores y decodificación especulativa

Dos cambios distintos en una fase, con la misma regla: **medir lo que se pueda y etiquetar lo
que no**.

## Qué es medido y qué es declarado

| Dato | Naturaleza | Cómo se obtiene |
| --- | --- | --- |
| Contrato de cada motor (ruta, cuerpo, respuesta, errores) | **medido** | servidores HTTP en proceso que responden como cada motor |
| Que tres motores conviven en un pipeline | **medido** | `backend_federation.rs`, ejecución real |
| Que elegir por nodo no empeora la mediana | **medido** | A/B intercalado, mismo motor en memoria con costes declarados |
| Tasa de aceptación especulativa | **medido** | simulación con semilla fija, 5 000 rondas |
| Que esa tasa coincide con `Σ min(p,q)` | **medido** | barrido completo contra el valor teórico |
| Coste por token de `vLLM` / `llama.cpp` / `MLC` | **declarado** | orden de magnitud publicado; **no** medido aquí |
| Ganancia de latencia de la decodificación especulativa | **predicha** | se deriva de `tokens_per_pass`, no se cronometra |

Los tres motores reales **no están instalados** en la máquina donde se escribió esto. Lo que se
verifica es que la petición sale con la forma correcta y que la respuesta se interpreta; que el
motor genere buenos tokens no lo puede demostrar este repositorio.

## Elección de motor por nodo

La política vive en `mesh_orchestrator::plan_backends` y se ejercita en
`crates/core/mesh-orchestrator/tests/backend_federation.rs`.

| Nodo | Perfil | Motor | Razón |
| --- | --- | --- | --- |
| `torre` | 24 GB VRAM | `vLLM` | el batching continuo tiene con qué llenarse |
| `t14` | sin VRAM, 8 TOPS NPU | `MLC-LLM` | compila para el NPU |
| `viejo` | sin acelerador | `llama.cpp` | es el único que rinde en CPU pura |

`is_heterogeneous` devuelve `true` para esa lista y `false` para dos torres idénticas: si la
federación no aporta nada a un despliegue concreto, el programa lo dice en vez de vender la
capacidad.

## Decodificación especulativa: el barrido de aceptación

Ejecutado con `--rounds 5000 --draft-tokens 4` y vocabulario de 64 símbolos. `divergence` es
cuánto se separa el borrador del objetivo; `total_variation` es la magnitud medible equivalente.

| Divergencia | Variación total | Aceptación esperada | **Aceptación medida** | Tokens por pasada |
| --- | --- | --- | --- | --- |
| 0,02 | 0,009 | 0,991 | **0,991** | 4,907 |
| 0,05 | 0,023 | 0,977 | **0,978** | 4,779 |
| 0,10 | 0,046 | 0,954 | **0,955** | 4,564 |
| 0,20 | 0,092 | 0,908 | **0,913** | 4,201 |
| 0,40 | 0,185 | 0,815 | **0,823** | 3,525 |
| 0,80 | 0,369 | 0,631 | **0,646** | 2,512 |

Tres cosas que dice la tabla, y una que no:

1. **La aceptación medida sigue a la teórica en todo el barrido** (desviación máxima 0,009). Eso
   valida el muestreo por rechazo, no sólo su resultado: si la regla fuera «aceptar si
   coincide», la columna medida se despegaría de `Σ min(p,q)` en las primeras filas.
2. **El criterio de la fase —acierto > 60 %— se cumple incluso con el borrador muy divergente**
   (0,646 con variación total 0,369). Con un borrador razonable el acierto es del 90–99 %.
3. **`tokens_per_pass` no es `draft_tokens`.** Con aceptación 0,955 y `k = 4` se producen 4,564
   tokens por pasada del objetivo, no 5: el prefijo se corta en el primer rechazo.

Lo que **no** dice: cuánto baja la latencia. Eso depende de cuánto cuesta una pasada del
objetivo frente a una del borrador, y aquí no hay dos modelos cargados. La ganancia se
**predice** con `tokens_per_pass` y se etiqueta como predicción.

## Reproducirlo

```bash
cargo run --release -p hecate_node -- speculative --rounds 5000 --draft-tokens 4
cargo test -p mesh_orchestrator --test backend_federation
cargo test -p mesh-worker-net backend
```

La salida del primer comando lleva `"acceptance": "medida"` y
`"latency_gain": "predicha a partir de tokens_per_pass, no medida"` dentro del propio JSON.

## Lo que este benchmark no demuestra

- **Que `vLLM` sea más rápido que `llama.cpp`.** Se asume el orden de magnitud publicado por
  cada proyecto; medirlo exige instalarlos y una tarjeta que aquí no hay.
- **Que el pipeline heterogéneo funcione sobre red real.** El test usa el motor en memoria: mide
  cableado y política, no transporte. Eso es la fase 6.
- **Que la decodificación especulativa acelere en producción.** Depende del cociente entre el
  coste de una pasada del borrador y del objetivo, que no se ha medido.
