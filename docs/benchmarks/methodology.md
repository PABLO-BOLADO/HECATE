# Metodología de medición

Este documento existe porque una cifra sin método no es un dato: es una afirmación. Aquí se
registra **qué se midió, cómo, con qué binario, cuántas veces**, y —lo más importante— **qué
no se midió**.

## Reglas

1. **Siempre binario de release.** El benchmark de cómputo da **0,49 GFLOPS en debug** y
   **34-37 GFLOPS en release**: 70× de diferencia. El binario se niega a medir en debug
   (`--allow-debug` lo fuerza, y entonces la cifra no sirve para decidir nada). `verify.sh`
   comprueba que la negativa ocurre de verdad.
2. **Mediciones intercaladas cuando se comparan dos versiones.** Un A/B en dos sesiones
   distintas mide la deriva térmica del equipo, no el cambio. En la fase 6 una comparación
   secuencial dio «681 → 627 rps» (una regresión del 8 %); al intercalar A/B en el mismo
   proceso la diferencia real era **613,8 → 614,2 rps**, ruido puro. Ver
   [`hot-paths.md`](performance/hot-paths.md).
3. **Nada se declara medido sin un comando reproducible.** Cada tabla indica cómo se obtuvo.
4. **Lo que no se midió se dice.** Un hueco honesto es información; un número inventado es un
   error con fecha.

## Qué mide cada herramienta

| Herramienta | Qué mide | Repeticiones | Dónde se guarda |
| --- | --- | --- | --- |
| `hecate-node profile` | GFLOPS, ancho de banda, disco, latencia de red del nodo local | 3 (matmul), 21 muestras (red) | `docs/benchmarks/hardware-local.json` |
| `hecate-node bench --mock` | Latencia y throughput del plano de control con datos simulados | `--requests` por nivel, 3 niveles | tabla en `README.md` |
| `hecate-node bench --compute-latency-ms N` | Lo mismo, con cómputo inyectado para que el camino caliente tenga carga realista | 5 repeticiones intercaladas | [`hot-paths.md`](performance/hot-paths.md) |
| `scripts/measure-host-guarantee.ps1` | CPU y RAM del proceso, y latencia bajo carga externa del host | ventana de 25 s, muestreo 250 ms | `docs/benchmarks/host-guarantee.json` |
| `cargo test --workspace` | Corrección, no rendimiento | 1 | — |
| `just fuzz` | Robustez ante bytes basura | 60 s por defecto | — |

## Por qué `bench` necesita `--compute-latency-ms`

Con el plano de datos simulado a 0 ms, una petición atraviesa el camino caliente en
microsegundos: el tiempo se va en TCP y en el framing, y **cualquier punto de serialización
queda invisible**. Eso explica que optimizaciones estructurales correctas (quitar un cerrojo
exclusivo del camino caliente) no mostraran mejora en la fase 6.

Con `--compute-latency-ms 5` el mock tarda 5 ms por fragmento, como un modelo pequeño real.
Un pipeline de 3 nodos y 12 capas atraviesa unos diez fragmentos, de ahí p50 ≈ 50 ms. En ese
escenario el cerrojo **sí** se solapa entre peticiones… y aun así la diferencia medida fue
inexistente. La conclusión honesta está en [`hot-paths.md`](performance/hot-paths.md).

## Qué NO se ha medido

| Cosa | Por qué |
| --- | --- |
| Perfil de los tres nodos del plan (Geekom, T14, ThinkPad antiguo) | **no hay acceso de red**; sus perfiles son declarados, no medidos (ver `portability.md`) |
| Garantía del 30 % de CPU/RAM en esos tres nodos | misma razón: sólo se ha medido este equipo |
| Rendimiento con un modelo de verdad (PyTorch) | el plano de datos de las mediciones es simulado; con cómputo real las cifras serían otras |
| Ancho de banda de red entre nodos | sólo hay loopback en este equipo (`0,036 ms`), que no es un enlace |
| Consumo energético | el catálogo lo predice (`predict_energy_j`), no se mide con vatímetro |
| GPU AMD / Apple Silicon | no hay hardware para probarlo |

## Cómo leer las cifras de este repositorio

- **`34-37 GFLOPS`** es un *suelo*, no un techo: el benchmark es una multiplicación de
  matrices sin SIMD explícito ni BLAS. Un `torch.matmul` daría mucho más.
- **`12-20 GB/s`** varía entre ejecuciones (copia de 32 MiB); el rango importa más que el
  punto medio.
- **Las latencias del pipeline** son del plano de control con datos simulados. Incluyen TCP,
  framing y enrutamiento; **no** incluyen inferencia real.
- **La huella del 8,1 % de CPU** es del *plano de control*. Con el plano de datos cargando un
  modelo, la CPU será otra cosa: la garantía de convivencia se refiere al enjambre completo y
  hoy sólo está verificada para el control.

## Reproducir desde cero

```bash
cargo build --release -p hecate_node
./target/release/hecate-node profile --out docs/benchmarks/hardware-local.json
just bench 400
just guarantee 25
just fuzz 60
```

Todo sin red salvo `just links`, que es la única tarea que sale a Internet y por eso no está
en `just check`.
