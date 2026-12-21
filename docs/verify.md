# Verificación local

HECATE **no usa CI en la nube**. No hay `.github/workflows/`, ni CircleCI, ni GitLab CI.
La calidad se garantiza en la máquina de quien escribe el código, con dos scripts del
repositorio.

## 1. Por qué

| Motivo | Detalle |
| --- | --- |
| **Soberanía** | El criterio de calidad es un fichero del repositorio, auditable y versionado. |
| **Coste cero** | Sin minutos de CI, sin cuotas, sin runners que cambian de versión sin avisar. |
| **Independencia** | Migrar el proyecto a otro *forge* no obliga a reescribir la verificación. |
| **Reproducibilidad** | `pyproject.toml` fija ruff/mypy/pytest y `Cargo.toml` fija los lints de Rust. |
| **Cobertura de la arquitectura real** | Al ser un sistema híbrido, la verificación cubre **los dos planos**: si solo se verificara Python, el código más crítico (el bucle de red en Rust) quedaría sin red. |

La contrapartida aceptada: no hay una "insignia verde" pública generada por un servicio
externo. La insignia del README es un SVG local (`docs/badges/local-verify.svg`) que
documenta el modelo elegido, no un semáforo remoto.

## 2. Requisitos

### Plano de datos (Python)

- Python 3.10 o superior.
- Dependencias de desarrollo:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

`[dev]` instala `ruff`, `mypy`, `pytest`, `pytest-cov` y `grpcio-tools`.

### Plano de control (Rust)

- Rust **1.89** o superior (edición 2024; los cerrojos de fichero de la biblioteca estándar).

```bash
# Windows: target GNU + linker de MinGW, sin Visual Studio
winget install Rustlang.Rustup
rustup default stable-x86_64-pc-windows-gnu
winget install BrechtSanders.WinLibs.POSIX.MSVCRT

# Linux / macOS
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
```

Si no tienes toolchain Rust, `SKIP_RUST=1 ./scripts/verify.sh` ejecuta solo el plano de
datos (útil para editar documentación o el modelo). El hook `pre-push` **no** lo salta.

## 3. `scripts/verify.sh`

```bash
./scripts/verify.sh
```

**197 pasos**, en orden y con aborto al primer fallo:

> **Los cuatro números viajan juntos y el cuarto se deriva**: **197 / 192 / 190 / 185**.
> `SKIP_RUST=1` resta los 5 del plano de control, `SKIP_PYTHON=1` los 7 del plano de datos, y el
> cuarto es `197 − 5 − 7`. Escrito a mano se quedó atrás tres rondas seguidas; ahora lo calcula
> `verify.sh` (líneas de `STEPS_DE_RUST` / `STEPS_DE_PYTHON`) y el guardián del final aborta con
> «se anunciaron N pasos y se ejecutaron M» si alguno se mueve solo.

| # | Qué se comprueba | Cómo se arregla |
| --- | --- | --- |
| 1 | `ruff check`: lint del plano de datos. | `python -m ruff check --fix .` |
| 2 | `ruff format --check`: formato estable. | `python -m ruff format .` |
| 3 | `mypy`: tipado estricto de `python/hecate`. | Corregir anotaciones; no añadir `# type: ignore` sin motivo. |
| 4 | `pytest` con cobertura mínima del 70 %. | Añadir tests; nunca bajar el umbral sin justificarlo. |
| 5 | Los stubs de Python coinciden con `proto/hecate.proto`. | `bash scripts/gen-proto.sh` |
| 6 | El fixture de cuantización sigue describiendo lo que hace el algoritmo. | `just fixture` |
| 7 | El ratio de aceleración del ADR 0001 coincide en los dos planos. | `just fixture` |
| 8 | `cargo fmt --all -- --check`. | `cargo fmt --all` |
| 9 | `cargo clippy` con `pedantic` y warnings como error. | Corregir el aviso; no silenciarlo sin justificar el `#[allow]`. |
| 10 | `cargo test --workspace`, doctests incluidos. | Corregir el test o el código, nunca ambos a la vez. |
| 11 | `cargo build --release -p hecate_node`. | Revisar el toolchain (ver §2). |
| 12 | El binario de debug se niega a medir. | Si mide, el guardián `require_release` se rompió. |
| 13 | La versión es la misma en los ocho sitios que la muestran. | `just versions` dice cuál está atrás. |
| 14 | Ficheros de política, visibilidad y recetas del `justfile`. | Crear el fichero que falte. |
| 15 | Las cifras publicadas coinciden con `examples/metrics.json`. | `bash scripts/count-tests.sh && python scripts/sync_metrics.py` |
| 16 | `git`: sin stashes y sin ficheros sin seguimiento que no viajarán en el push. | `git add` lo que falte; recuperar el stash antes de seguir. |
| 17 | El laboratorio Docker es coherente. **No levanta contenedores.** | Corregir el compose o el script; si falta PyYAML, instalar `.[dev]`. |
| 18 | La política de reparto no resta: ninguna activa baja de la constante. | Revisar la política; la cifra está en `metrica_23`. |
| 19 | El juez activo no puede perder contra la constante (bar oficial). | Si pierde, el juez dejó de estar en el camino de la petición. |
| 20 | `README.md`, `docs/*.md`, `docs/adr/` y `docker/` existen y superan `MIN_DOC_BYTES`. | Escribir documentación real, no esqueletos. |
| 21 | Las cifras del NCM declaran su procedencia y los ADR están indexados. | `python scripts/check-release-gate.py` dice qué falla. |
| 22 | El porcentaje del documento coincide con `scripts/compute-progress.py` (±2 puntos). | `python scripts/compute-progress.py` y actualizar `docs/operations/real-progress.md`. |
| 23 | Las once reglas no negociables del ADR 0040. | `python scripts/check-rules.py` dice cuál está en rojo. |
| 24 | El backlog gestionado: ≤15 abiertos, cada uno con dueño, fecha y criterios, y cada eliminado con su ADR (reglas 25–27 del ADR 0045). | `python scripts/check-rules.py --solo-backlog` dice cuál es la fila que falta o sobra. |
| 25 | Cero tickets huérfanos: cada fila del inventario ejecuta su verificador y todas pasan (reglas 29–32 del ADR 0055). | `python scripts/audit-tickets.py` dice cuál es el huérfano. |
| 26 | El documento de capacidad coincide con el cálculo de la Regla 33 (±1 punto). | `python scripts/compute-capacity.py` y actualizar `docs/operations/real-progress.md`. |
| 27 | La capacidad sube al menos dos puntos frente al release anterior (Regla 38). **Mide y publica; no corta**: el corte lo hace `tag-release.sh`. | Si no sube, el release es un parche con la cifra publicada, no un minor. |
| 28 | `examples/api-latency.json` existe, dice `medido: true`, trae los seis números de la Regla 39 y las cinco capas de la 44, y el overhead **es** la suma de las cuatro capas (Regla 39 y 44). | `python scripts/measure-api-latency.py` |
| 29 | `examples/intelligence-scaling.json` existe con tres puntos de `N` distinto, sus cuatro componentes y los pesos sumando 1 (Regla 40). | `python scripts/measure-intelligence.py` |
| 30 | `examples/casuisticas.json` existe con veinte escenarios, cada uno con su procedencia declarada y ninguno medido en rojo (Reglas 43 y 10). | `python scripts/test-casuisticas.py` |
| 31 | Ningún umbral declarado imposible se queda sin renegociar: cada uno tiene su fila en el ADR 0066 y su cifra nueva (Regla 46). | `python scripts/check-rules.py --solo-umbral` nombra el que falta. |
| 32 | Los cinco medidores declaran calentamiento y el registro dice qué se descartó (Regla 47). | `python scripts/check-rules.py --solo-calentamiento` dice cuál no calienta. |
| 33 | Los dos arneses de palancas declaran `interleaved` y cada palanca trae su base medida en la misma sesión (Regla 48). | `python scripts/check-rules.py --solo-intercalado` dice qué palanca no tiene base. |
| 34 | Ninguna capa de latencia se publica sin declarar cómo se midió, y ninguna es un reparto del resto (Regla 49). | `python scripts/check-rules.py --solo-imputado` nombra la capa imputada. |
| 35 | La ronda anterior cerró el 85 % de su deuda, o esta se declara de estabilización y no abre features (Regla 50). | `python scripts/check-rules.py --solo-estabilizacion` da el porcentaje y lo que falta. |
| 36 | **Las cinco reglas anteriores saben fallar**: se rompe el prerrequisito de cada una y se comprueba que se pone en rojo, y se restaura. | `python scripts/test-negative-control.py` dice cuál se quedó en verde. |
| 37 | Ningún ticket de la ronda queda en estado prohibido (`pendiente`, `en_progreso`, `casi_hecho`, `parcial`), y cada `propuesta_con_ADR` apunta a un ADR que declara los cinco campos (Regla 51). | `python scripts/check-rules.py --solo-cierre` nombra el ticket y el campo que falta. |
| 38 | La tesis se mide con **frontera de Pareto**: el informe no dice «domina» ni «supera», o los tickets T17–T21 están declarados como propuesta (Regla 52). | `python scripts/check-rules.py --solo-pareto` dice qué delator encontró. |
| 39 | El perfil de expertos usa el **mismo juez**, la **misma fuente de latencia** y **sin fuga**, o sus tickets están como propuesta (Regla 53). | `python scripts/check-rules.py --solo-perfil` nombra la declaración que falta. |
| 40 | Especializado vs multipotencial declara el ganador de las **seis** dimensiones, o sus tickets están como propuesta (Regla 54). | `python scripts/check-rules.py --solo-especializacion` dice qué dimensión no tiene ganador. |
| 41 | Cada ticket ejecutado declara horas estimadas, reales y su desvío, y el desvío cuadra con las dos horas (Regla 55). | `python scripts/check-rules.py --solo-horas` nombra el ticket o el descuadre. |
| 42 | La estimación de hardware declara la ronda en que se revisó, las semanas y la fecha estimada (Regla 56). | `python scripts/check-rules.py --solo-estimacion` dice qué falta. |
| 43 | El **objetivo a fuego** está escrito: el ADR 0077 declara células autónomas, roles heterogéneos y emergencia (Regla 0). | `python scripts/check-rules.py --solo-objetivo` dice qué pieza falta. |
| 44 | El **banco compuesto** existe con ≥20 tareas que piden ≥2 capacidades y ninguna célula sola resuelve (Regla 57). | `python scripts/check-rules.py --solo-colectiva` cuenta las tareas. |
| 45 | La **tesis falsada no se ha re-medido** con el banco de 140 (Regla 58). | `python scripts/check-rules.py --solo-remedicion` dice si se ejecutó. |
| 46 | El **veredicto** de inteligencia colectiva es `sí` o `no`, sin salidas intermedias (Regla 59). | `python scripts/check-rules.py --solo-veredicto` dice qué encontró. |
| 47 | Los **roles heterogéneos** se miden en las tres configuraciones y el informe declara el ganador por dimensión (Regla 61). | `python scripts/check-rules.py --solo-roles` dice qué configuración falta. |
| 48 | Cada **estimación** declara un script como fuente, no una regla de tres a mano (Regla 60). | `python scripts/check-rules.py --solo-estimaciones` nombra la que falla. |
| 49 | El informe de inteligencia colectiva declara, **por dimensión**, lo que aporta el intersticio y lo que aporta la suma (Regla 62). | `python scripts/check-rules.py --solo-doble-naturaleza` cuenta las columnas. |
| 50 | Las **dos bandas**, 0,60 y 0,70, se publican con su recuento y su interpretación; publicar una sola es elegir el umbral que conviene (Regla 63). | `python scripts/check-rules.py --solo-bandas` dice cuál falta. |
| 51 | La matriz **A/B/C/D** tiene las cuatro configuraciones en cuatro dimensiones, con D como control negativo (Regla 64). | `python scripts/check-rules.py --solo-matriz` dice qué configuración falta. |
| 52 | El **paper** tiene las ocho secciones y ≥ 10 referencias con identificador verificable, y publica el resultado negativo (Regla 65). | `python scripts/check-rules.py --solo-paper` dice qué sección falta. |
| 53 | La banda 0,70 se ataca **por causa**, con las tres hipótesis y un resultado por cada una (Regla 66). | `python scripts/check-rules.py --solo-banda070-causa` dice qué hipótesis no tiene resultado. |
| 54 | El **banco compuesto pesa ≥ 0,04** en la fórmula de capacidad, su fuente nombra el banco y la suma de `PESOS` sigue siendo 1,0000 (Regla 67). | `python scripts/check-rules.py --solo-capacidad-compuesta` dice el peso, la suma o el delta que falta. |
| 55 | Los dos bancos compuestos **no comparten ninguna `tarea_de_origen`** y el informe publica las dos cifras con los dos `p` y la palabra «frágil» (Regla 68). | `python scripts/check-rules.py --solo-validacion-independiente` lista las tareas compartidas. |
| 56 | Las **cuatro formulaciones** de composición existen en el arnés, el A/B está publicado y la adoptada lleva su criterio de +0,03 (Regla 69). | `python scripts/check-rules.py --solo-composicion` dice qué formulación falta. |
| 57 | La latencia se publica **con su rango**, con ≥ 10 repeticiones, y el umbral de `ttft_p50` sigue siendo 210 ms (Regla 70). | `python scripts/check-rules.py --solo-instrumento` dice el recuento, el rango o el umbral. |
| 58 | Cada **especialista añadido** tiene las tres condiciones medidas en A/B intercalado —score, `p` y tokens—, o el análisis del pool está publicado (Regla 71). | `python scripts/check-rules.py --solo-especialistas` dice qué condición falta. |
| 59 | Los **bancos ciegos** están sellados con `sha256` y la fecha del sello **precede** a la de la medición (Regla 72). | `python scripts/check-rules.py --solo-ciego` nombra el banco sin sello o con el sello posterior. |
| 60 | Cada banco declara **`N` y su potencia** calculada con la fórmula de la prueba de signos, no con `1 − (1−p0)^N` (Regla 73). | `python scripts/check-rules.py --solo-potencia` dice qué banco no declara potencia. |
| 61 | La **genealogía** de cada banco publica fuente, fecha, conocimiento previo y hash (Regla 74). | `python scripts/check-rules.py --solo-genealogia` lista la fila que falta. |
| 62 | El **veredicto** de la ronda es `real`, `frágil` o `artefacto`, sin cuarto escenario (Regla 75). | `python scripts/check-rules.py --solo-veredicto-79` dice qué falta. |
| 63 | El **pool declara su número de `Specialist`** y, si no llega a dos, la matriz A/B/C/D **no se mide** y el motivo se publica (Regla 76). | `python scripts/check-rules.py --solo-pool-specialist` cuenta los especialistas. |
| 64 | Las **cinco capas de comunicación** existen en el código, tienen latencia medida y al menos tres caben en su objetivo (Regla 77). | `python scripts/check-rules.py --solo-comunicacion` nombra la capa o la cifra que falta. |
| 65 | La inteligencia del tejido se mide en **cuatro ejes** y cada uno tiene cifra (Regla 78). | `python scripts/check-rules.py --solo-inteligencia-holistica` dice qué eje falta. |
| 66 | La **cobertura** se mide por unidad de **cómputo total** y declara el requisito de cinco muestras (Regla 79). | `python scripts/check-rules.py --solo-cobertura` detecta el denominador elegido a posteriori. |
| 67 | La **coherencia** se mide como `utilizado / disponible` y publica los umbrales 0,3 y 0,5 (Regla 80). | `python scripts/check-rules.py --solo-coherencia` nombra lo que falta. |
| 68 | La **versatilidad** se mide en categorías **y** formatos, con el umbral del 50 % declarado (Regla 81). | `python scripts/check-rules.py --solo-versatilidad` dice qué dimensión falta. |
| 69 | La **superioridad por construcción** se declara en el ADR 0111 y el informe da **nivel, cuello y plan por eje**, sin «artefacto» como veredicto (Regla 82). | `python scripts/check-rules.py --solo-superioridad` rechaza el veredicto prohibido. |
| 70 | El **bus corre en el camino de la petición**: `ingress.rs` lo cablea, un test HTTP real comprueba que las capas se ejecutan y el A/B con `HECATE_BUS=0` demuestra que el interruptor apaga algo (Regla 83). | `python scripts/check-rules.py --solo-bus-cableado` falla si el grep da cero o si el A/B no separa las dos variantes. |
| 71 | El **juez distingue acuerdo de corrección**: tres componentes con pesos 40/40/20 y desglose por tarea publicado (Regla 84). | `python scripts/check-rules.py --solo-juez-multi` nombra el componente o el peso que falta. |
| 72 | El **pool tiene dos `Specialist` con nichos distintos**, o el bloqueo declarado con su ADR y su ruta de descarga (Regla 85). | `python scripts/check-rules.py --solo-pool-v81` cuenta los especialistas y comprueba que los nichos no se repiten. |
| 73 | El **eje de capacidad** declara la arquitectura con la que se midió —bus, componentes del juez, número de `Specialist`— y su nivel es uno de los de R82 (Regla 86). | `python scripts/check-rules.py --solo-capacidad-v81` falla si la cifra viaja sin su arquitectura. |
| 74 | El **veredicto es «cuánto», no «sí»**: los cuatro ejes con cifra, nivel y cuello, sin frase prohibida (Regla 87). | `python scripts/check-rules.py --solo-manifestacion-v81` rechaza el eje sin cuello y el veredicto global. |
| 75 | Los **cuatro ejes pesan en la fórmula**, los 25 pesos suman **1,00** y cada artefacto declara su `formula` y sus `valores` (Regla 88). | `python scripts/check-rules.py --solo-capacidad-4ejes` nombra el eje que falta y dice cuánto suman los pesos. |
| 76 | Cada ticket declara su **`ruta_pedida`** y toda consolidación tiene un ADR que **nombra el contenido** (Regla 89). | `python scripts/check-rules.py --solo-ruta-artefacto` lista los tickets sin ruta pedida. |
| 77 | El **delta de capacidad declara contra qué release compara** y, si no cumple, qué versión `.1` emite (Regla 90). | `python scripts/check-rules.py --solo-r38-reformulada` rechaza un `cumple` bajo el umbral y un `no cumple` sin `.1`. |
| 78 | **Dos bancos ciegos**, sellados con `sha256` antes de medir, **disjuntos**, y la medición cita el sello (Regla 91). | `python scripts/check-rules.py --solo-bancos-ciegos` falla si comparten tarea o si el sello no cuadra. |
| 79 | Un **control negativo por eje**, con su desenlace publicado y su cifra barajada, y un documento por eje (Regla 92). | `python scripts/check-rules.py --solo-control-negativo` rechaza el eje `sin control` y el `artefacto` que sigue en la fórmula. |
| 80 | La **coherencia cuenta contribuciones supervivientes** y su suelo es cero: `seleccion` da `1/3` exacto y la ablación lo demuestra (Regla 93). | `python scripts/check-rules.py --solo-coherencia-supervivientes` exige `supervivientes / consultadas` y un control de ablación que discrimine. |
| 81 | Cada **`Specialist` aporta modelo y nicho únicos**, con la nota del nicho medida (Regla 94). | `python scripts/check-rules.py --solo-specialist-distinto` falla si dos `Specialist` comparten modelo. |
| 82 | La **agregación compone o se declara selección**, con supervivientes, cobertura y tokens publicados (Regla 95). | `python scripts/check-rules.py --solo-agregacion-compone` exige el módulo y las tres cifras en el informe. |
| 83 | El **juez verifica el hecho** cuando es verificable y declara el fallback semántico (Regla 96). | `python scripts/check-rules.py --solo-juez-correccion` exige las cuatro vías y el porcentaje frente al 30 %. |
| 84 | El **bug raíz se diagnostica antes** de tocar el pool o el juez (Regla 97). | `python scripts/check-rules.py --solo-diagnostico-antes` exige causa raíz con cifra y los bugs falsados declarados. |
| 85 | La **cifra retractada se sustituye y la errata queda publicada** (Regla 98). | `python scripts/check-rules.py --solo-errata` falla si el informe afectado sigue citando la cifra vieja como vigente. |
| 86 | La **síntesis de fragmentos compone por tipo**, y la lista de tipos indivisibles vive en el módulo, no en el medidor (Regla 105). | `python scripts/check-rules.py --solo-sintesis-tipo` falla si el módulo y el artefacto declaran tipos distintos o si un tipo indivisible se mueve. |
| 87 | La **ablación decide**: quitar la síntesis tiene que quitar el efecto, y fusionar sin enrutar no puede empatar con la declarada (Regla 106). | `python scripts/check-rules.py --solo-ablacion` compara las tres variantes del artefacto. |
| 88 | El **efecto vive en los dos bancos**, no en uno solo (Regla 107). | `python scripts/check-rules.py --solo-dos-bancos` falla si el delta es negativo o nulo en alguno de los bancos ciegos. |
| 89 | El **juez lee la respuesta final** por afirmación y no por posición, y la medición publica regresiones y falsos positivos (Regla 111). | `python scripts/check-rules.py --solo-juez-final` exige las dos piezas, que la rama numérica no entre en referencias de código y ≥80 % de detección. |
| 90 | La **composición por pasos** se mide en las cinco categorías y cada una declara su veredicto (Regla 112). | `python scripts/check-rules.py --solo-pasos` falla si la tabla no cubre las cinco o no cita su ADR. |
| 91 | La **proyección de capacidad se verifica** y el desvío declara su causa (Regla 113). | `python scripts/check-rules.py --solo-proyeccion-v86` exige el numerador recableado y el denominador del router intacto. |
| 92 | El **banco de creatividad tiene 20 tareas componibles** selladas antes de medir (Regla 114). | `python scripts/check-rules.py --solo-banco-creatividad` falla si falta el hash, sobran o faltan tareas, o alguna no declara dos `Multipotential`. |
| 93 | La **ganancia se publica en total y por categoría**, y lo declarado cuadra con los deltas (Regla 115). | `python scripts/check-rules.py --solo-ganancia-categoria` compara las categorías ganadas declaradas con las que dicen los deltas. |
| 94 | Los **bancos nuevos son componibles**: ≥3 piezas por tarea, pasos contiguos, y ninguna pieza sola da la referencia (Regla 116). | `python scripts/check-rules.py --solo-banco-componible` re-ejecuta el auditor; un `componible: true` sin re-auditar es una promesa. |
| 95 | La **composición lee las piezas del banco**, no de una heurística sobre el enunciado (Regla 117). | `python scripts/check-rules.py --solo-composicion-bancos` exige `fuente_de_piezas: "banco"` y las cuatro claves por pieza. |
| 96 | El **eje de capacidad se re-mide** con el juez corregido y los parámetros congelados (Regla 118). | `python scripts/check-rules.py --solo-capacidad-remide` exige semilla, caída mínima y que el artefacto `v82` siga en el árbol. |
| 97 | El **banco de creatividad se puede medir** y su sello **se recalcula** (Regla 119). | `python scripts/check-rules.py --solo-creatividad-medida` reproduce el `sha256`; un sello que no se recalcula no sella. |
| 98 | El **juez se audita contra un tercero** y declara el límite de su acierto numérico (Regla 120). | `python scripts/check-rules.py --solo-juez-fp` exige el motivo del hueco y el límite del 92,02 %. |
| 99 | La **fórmula respeta el veredicto del control negativo**: un eje retirado aporta 0 (Regla 121). | `python scripts/check-rules.py --solo-formula-respeta-control` lee el flag, mira que el estado sea 0 y que la cifra haya bajado. |
| 100 | La **puerta corre en un worktree** sobre el commit, no sobre el árbol de trabajo (Regla 122). | `python scripts/check-rules.py --solo-puerta-worktree` exige `worktree add`, `reset --hard`, `PYTHON` y la autoprueba. |
| 101 | **Un concepto, una cifra**: el artefacto de eje superado se marca y deja de leerse (Regla 123). | `python scripts/check-rules.py --solo-concepto-unico` falla si dos artefactos difieren y ninguno declara `superado_por`. |
| 102 | El **presupuesto de generación** se declara con números y no pasa de 500 pendientes (Regla 124). | `python scripts/check-rules.py --solo-presupuesto-generacion` exige las cinco columnas y el total. |
| 103 | La **etiqueta del juez es humana** y la hoja ciega no lleva la nota (Regla 125). | `python scripts/check-rules.py --solo-etiqueta-humana` exige 21 respuestas, semilla y cero columnas del juez. |
| 104 | Cada eje **declara su resolución** y no se afirma nada por debajo (Regla 126). | `python scripts/check-rules.py --solo-resolucion-eje` compara la suma publicada con la de los artefactos. |
| 105 | **Preflight por commit y push por fase**, con `HECATE_FAST` prohibido en el push (Regla 127). | `python scripts/check-rules.py --solo-cadencia-push` exige el preflight, las seis fases y la prohibición. |
| 106 | **Un commit por fase**, con su `sha` y su preflight medido (Regla 128). | `python scripts/check-rules.py --solo-commit-fase` exige una fila por fase en `cadencia-v89.md` y `sha` en las cerradas. |
| 107 | El **libro de obra** comprueba el disco y no se cree a sí mismo (Regla 129). | `python scripts/check-rules.py --solo-constancia` lee `rounds/v89/ledger.json` y exige que cada artefacto cerrado **exista**. |
| 108 | El **traspaso se prueba**: 0 fases repetidas, 0 saltadas, 0 reabiertos (Regla 130). | `python scripts/check-rules.py --solo-traspaso` exige las tres cifras en cero y **un solo** comando. |
| 109 | **Orden monótono**: ninguna fase se salta y ninguna cierra con trabajo abierto (Regla 131). | `python scripts/check-rules.py --solo-orden-fases` rechaza los cinco estados prohibidos. |
| 110 | El **techo de tickets** se declara y cuadra en las tres cuentas (Regla 132). | `python scripts/check-rules.py --solo-techo-tickets` compara declarados, suma de fases y lista. |
| 111 | La **condición de un ítem se deriva ejecutando su fórmula** (Regla 133). | `python scripts/check-rules.py --solo-condicion-derivada` reejecuta `rampa-ticks.py` y exige 44/61 y 33/61. |
| 112 | El **cuello se nombra con su tabla**, y la tabla manda (Regla 134). | `python scripts/check-rules.py --solo-cuello-con-tabla` exige el coste 0,1473 y 0,0912 y cuatro candidatos. |
| 113 | La **verificación cruza células**: una sola célula no es intersticio (R95 aplicada). | `python scripts/check-rules.py --solo-verificacion-celulas` exige `celulas_usadas` por tarea y cero lecturas de la referencia. |
| 114 | El **tablero se ordena por `margen × antigüedad`**, no por margen (Regla 135). | `python scripts/check-rules.py --solo-tablero-ordenado` recalcula el orden (producto no creciente, estricto en la cabecera), exige antigüedad ≥ 3 en los tres primeros puestos y comprueba **cruzando con `PROCEDENCIA`** que 2 de esos 3 leen una fuente retirada. |
| 115 | **Ningún ítem se alimenta de un instrumento retirado**: los siete marcados están nombrados en un ADR (Regla 136). | `python scripts/check-rules.py --solo-fuente-vigente` falla si un ítem con `retirada` no aparece en ningún ADR. |
| 116 | La **antigüedad de la fuente se declara y se calcula**, no se escribe a mano (Regla 137). | `python scripts/check-rules.py --solo-antiguedad-fuente` exige ronda de medición e instrumento en los 25 ítems. |
| 117 | **Re-medir con otro instrumento no es re-medir una falsación**: los dos instrumentos viajan juntos (Regla 138). | `python scripts/check-rules.py --solo-instrumento-declarado` falla si un artefacto declara uno solo. |
| 118 | La **latencia se mide con 5 corridas** y publica mediana, rango y Δ mínima detectable (Regla 139). | `python scripts/check-rules.py --solo-latencia-rango` exige las cinco y la Δ mínima. |
| 119 | La **consulta la decide el tejido**, no `CONSULTADAS = 3`, y la ablación lo prueba (Regla 140). | `python scripts/check-rules.py --solo-consulta-adaptativa` exige tabla por `k`, ablación y la función en `runtime/`. |
| 120 | El **camino al hardware se decide con cifra**: cuatro tablas y una recomendación explícita (Regla 141). | `python scripts/check-rules.py --solo-hardware-decision` exige las cuatro secciones y el verbo de la recomendación. |
| 121 | La **medición hace el trabajo del producto**: dos recuentos de tokens y el cociente en banda (Regla 142). | `python scripts/check-rules.py --solo-instrumento-del-producto` falla si el cociente sale de `[0,9 · 1,1]` y el artefacto no se declara `no_comparable`. |
| 122 | La **verbosidad es una palanca con nota**: tokens y nota antes y después, y tres variantes (Regla 143). | `python scripts/check-rules.py --solo-verbosidad-con-nota` exige las cuatro cifras, la variante con razonamiento y el neto con sus tres sumandos. |
| 123 | Un **eje que premia acertar menos está invertido** y sale de la fórmula (Regla 144). | `python scripts/check-rules.py --solo-eje-no-invertido` recalcula la monotonía de la curva y la compara con el flag del artefacto. |
| 124 | Una **regla que no gobierna se ejecuta o se retira** (Regla 145). | `python scripts/check-rules.py --solo-reglas-gobiernan` exige el recuento `creadas / gobiernan / no` con las siete de la ronda. |
| 125 | El **óptimo se elige en la curva**, no entre dos candidatos (Regla 146). | `python scripts/check-rules.py --solo-curva-calidad-tokens` exige cuatro puntos y el óptimo, o la declaración de que está fuera del rango. |
| 126 | El **techo se recalcula** en la ronda que mueve un margen (Regla 147). | `python scripts/check-rules.py --solo-techo-recalculado` exige tabla de márgenes, delta y `superado_por` si cambió. |
| 127 | El **hardware se re-decide con la cifra de hoy** (Regla 148). | `python scripts/check-rules.py --solo-hardware-recalculado` exige las cuatro condiciones de A y una recomendación de las tres. |
| 128 | El **contrato de generación es único**: banco y binario reciben la misma instrucción (Regla 149). | `python scripts/check-rules.py --solo-contrato-unico` compara la huella del contrato con la del arnés y con el binario. |
| 129 | Una **palanca medida y no cableada lleva su precio** (Regla 150). | `python scripts/check-rules.py --solo-palanca-cableada` exige puntos, archivo del cableado y tope de una ronda sin cablear. |
| 130 | La **adopción se demuestra** con un test de extremo a extremo (Regla 151). | `python scripts/check-rules.py --solo-adopcion-demostrada` exige ≥3 tests que arrancan el binario, uno negativo y ninguno con `#[ignore]`. |
| 131 | Los **ítems se re-miden juntos** o no se cobra ninguno (Regla 152). | `python scripts/check-rules.py --solo-contrato-coherente` exige el contrato por ítem y los dos sub-totales que suman la capacidad. |
| 132 | El **throughput se mide con el mismo arnés** que la latencia (Regla 153). | `python scripts/check-rules.py --solo-throughput-con-latencia` exige 5 corridas, el mismo protocolo y la identidad dentro del 15 %. |
| 133 | El **contrato tiene tres parámetros** y los tres se verifican (Regla 154). | `python scripts/check-rules.py --solo-contrato-tres-parametros` exige instrucción, `max_tokens` positivo, plantilla y el recuento de truncadas. |
| 134 | La **meta declara su unidad**: tokens/s no es tareas/s (Regla 155). | `python scripts/check-rules.py --solo-meta-con-unidad` exige que la meta del throughput lleve su unidad y que cada ítem de `--json` la declare. |
| 135 | Un **brazo truncado no es un brazo**, y el sesgo tiene dirección (Regla 156). | `python scripts/check-rules.py --solo-brazo-no-truncado` exige truncadas y `n` por brazo, la dirección del sesgo y el umbral de comparabilidad. |
| 136 | El **presupuesto se reparte por prioridad**, con justificación (Regla 157). | `python scripts/check-rules.py --solo-presupuesto-repartido` exige generaciones por fase, la justificación de cada reparto y el total por debajo de 500. |
| 137 | Una **conclusión sobre instrumento roto se reabre**, con precio (Regla 158). | `python scripts/check-rules.py --solo-conclusion-reabierta` exige la conclusión anterior, la nueva, el precio y el veredicto. |
| 138 | **Una sola cifra por concepto** en el documento canónico (Regla 161). | `python scripts/check-rules.py --solo-cifra-unica` exige la cifra canónica y falla si un documento fechado publica otra sin `superado_por`. |
| 139 | La **fórmula lee el artefacto de la ronda vigente**, no el de la anterior (Regla 159). | `python scripts/check-rules.py --solo-contrato-de-la-ronda` falla si `compute-capacity.py` nombra un `-v94` con la ronda 95 vigente. |
| 140 | La **condición de un ítem sale de su rampa medida**, no del margen que hace falta (Regla 162). | `python scripts/check-rules.py --solo-condicion-rampa` exige la fila de 4 de 4 de una rampa ejecutada y el techo en puntos. |
| 141 | La **nota viaja con su fórmula efectiva**, con el componente ausente declarado (Regla 165). | `python scripts/check-rules.py --solo-formula-efectiva` exige pesos efectivos que suman 1,00, `componentes_ausentes` y la cuenta recalculable. |
| 142 | La **cola de latencia se publica** al lado del p50, aunque el ítem no la cobre (Regla 163). | `python scripts/check-rules.py --solo-item-con-cola` exige `p50` y `p95` por categoría con su `n`, y etiqueta donde el p95 supera la meta. |
| 143 | Una **palanca con neto ≤ 0 no se cablea**, y el bloqueo lo sujeta un test (Regla 164). | `python scripts/check-rules.py --solo-neto-del-banco` exige el neto sobre el **banco entero** con su signo, las categorías donde gana y donde pierde, y `tests/python/test_neto_del_banco.py`. |
| 144 | Una **función de conversión depende de sus argumentos**, con test de dos entradas (Regla 160). | `python scripts/check-rules.py --solo-funcion-con-args` exige las tres funciones con dos entradas distintas y salidas distintas. |
| 145 | El **eje se cobra con la cobertura del banco entero**, no con la parte que se leyó (Regla 167). | `python scripts/check-rules.py --solo-cota-inferior` falla si se cobra un eje medido sobre menos tareas de las que tiene el banco sellado en disco. |
| 146 | El **margen lleva su unidad y no pasa su techo** (Regla 168). | `python scripts/check-rules.py --solo-margen-con-unidad` exige `margen_puntos`, `margen_estado`, `techo_puntos` y `techo_estado` en los 25 ítems, y falla si `margen_puntos > techo_puntos`. Poner 3,9836 en `tareas_compuestas_resueltas` lo tumba. |
| 147 | La **ablación nombra el mecanismo, y no mueve el umbral** (Regla 169). | `python scripts/check-rules.py --solo-ablacion-nombrada` exige cinco estrategias con sus siete categorías, la causa nombrada cuando el tejido no gana, y `umbral_de_resuelta = 0,70`. Dejar `causa_nombrada` vacía o bajar el umbral a 0,60 lo tumba. |
| 148 | El repo **se publica en inglés, y traducir no cambia una cifra** (Regla 170). | `python scripts/check-rules.py --solo-idioma-ingles` exige el censo medido, cada lote con su estado, los cinco campos de R51 cuando es `propuesta_con_ADR`, y que **ningún documento declarado traducido conserve prosa en español** —tildes o giros de dos palabras, con los bloques de código excluidos—. Devolver una frase en español a `docs/vision.md`, o declarar 193 números donde había 194, lo tumba. |
| 149 | La **condición del release y la de la compra se publican juntas** (Regla 171). | `python scripts/check-rules.py --solo-dos-condiciones` exige las dos filas con su `exige`, su `hoy` y su `con_la_compra`, `quien_decide` nombrado, lo que la compra **no** desbloquea y la frase con las dos cifras cuando cruza el release y no la compra. Bajar la condición de compra a 72,60 para que encaje, o publicar solo una de las dos filas, lo tumba. |
| 150 | Una **ruta de software se cierra con fecha y criterio** (Regla 174). | `python scripts/check-rules.py --solo-ruta-con-fecha` exige las **cuatro** rutas del minor (A producto, B pool, C firma humana, D hardware) con `criterio`, `fecha`, `que_pasa_si_falla` y `coste` no vacíos, la `fecha` nombrando una ronda y **ninguna aplazada más de una ronda**, y el criterio de cierre de la ronda escrito (`18 of 22`). Dejar la `fecha` en blanco, borrar la ruta D, rebajar el criterio a 17 o aplazar la ruta A a la ronda 99 lo tumban; los cuatro rojos están en `scripts/rojo-reglas-v97.py`. |
| 151 | Una **composición no pierde los aciertos que ya estaban** (Regla 172). | `python scripts/check-rules.py --solo-composicion-preserva` exige que `examples/preservacion-v97.json` traiga la ablación y que **toda estrategia publique `preserva_los_aciertos`, `destruidos` y `creados`**; que una estrategia cableada con `preserva < 1,00` explique qué perdió; y que el **denominador esté declarado antes de medir** (las 22 discordantes de la ronda 96, no las que produzca la estrategia nueva). Cablear una regresiva sin marcarla, quitar la ablación o borrar `destruidos` lo tumban; los cinco rojos están en `scripts/rojo-reglas-v97.py`. |
| 152 | El **pool declara de qué modelos es**, y su techo viaja al lado (Regla 173). | `python scripts/check-rules.py --solo-pool-heterogeneo` exige la tabla `celula \| modelo \| sha256 \| bytes`, cuenta **`modelos_distintos` desde la tabla** en vez de creerlo del artefacto, comprueba que **dos cuantizaciones del mismo modelo cuentan como una** y que `pool_homogeneo` es cierto **si y solo si** hay un modelo, y publica el techo del eje (`discordantes / tareas`). Contar a mano, contar dos veces la misma célula o declarar homogéneo un pool de siete modelos lo tumban; los cinco rojos están en `scripts/rojo-reglas-v97.py`. |
| 153 | Un **coste se publica con el alcance de su aplicación**, y con su unidad (Regla 176). | `python scripts/check-rules.py --solo-coste-con-alcance` exige las cinco cláusulas: el `alcance_de_la_aplicacion` con numerador y denominador escritos, la `unidad_del_factor` nombrada (palabras o tokens, nunca las dos a la vez), las cinco lecturas del coste con la que **gobierna** y su porqué, el `veredicto` que se sigue del delta y no del deseo, y que ninguna lectura reste palabras a tokens. Publicar `47,797` —que sale de `(5 521,6 − 298 + 1 468) / 140`, restando palabras de tokens— o dejar `gobierna` sin nombrar lo tumban; los siete rojos están en `scripts/rojo-reglas-v98.py`. |
| 154 | Una **célula que no aporta no se dispara**, y su no-aporte se mide (Regla 175). | `python scripts/check-rules.py --solo-activacion-condicional` exige que cada tarea de `examples/preservacion-v98.json` publique `celulas_disparadas` y `celulas_que_aportaron`, que el recuento de aportantes cuadre con `supervivientes` (dos cifras para un concepto es R123), que una célula `inerte` no cuente como usada (R95), que estén **las dos rutas de coste** con la que gobierna marcada (R176) y que el artefacto **no publique ninguna puntuación previa de célula**: elegir por historial es un router y optimiza el baseline que el eje usa como rival (R7). Quitar los aportantes, contar una inerte como usada o añadir `celulas_usadas` lo tumban; los siete rojos están en `scripts/rojo-reglas-v98.py`. |
| 155 | Ningún **documento de trabajo vive fuera del repositorio** sin declararse (Regla 177). | `python scripts/check-rules.py --solo-fuera-del-repo` exige que `examples/rutas-fuera-del-repo.json` declare **toda** ruta externa con su `motivo` escrito, que ninguna ruta caiga en el **directorio de borrado rápido** de la raíz (`C:/tmp`, `/c/tmp`) y que toda ruta absoluta de `scripts/` y `tools/` esté declarada o viva dentro del repositorio. Añadir un script que escriba un documento en el directorio de borrado rápido lo tumba: el rojo está demostrado en la ronda 98 inyectando `SALIDA = "C:/tmp/documento-de-trabajo.md"` en un script y viendo la regla caer y el fichero restaurarse byte a byte. |
| 156 | El **idioma se mide por lo que se escribe**, no por cómo se acentúa (Regla 178). | `python scripts/check-rules.py --solo-idioma-vocabulario` exige que `examples/idioma-v98.json` mida **secuencias de palabras función** del español normalizadas por la longitud del documento, con su umbral y su **resolución declarada**; que la **autoprueba** —un texto en español **sin una sola tilde**— salga **roja**, porque es el caso que R170 deja pasar; que el **baseline** de los documentos que ya estaban en español esté **sellado** y su sello recompute (R72); que el check **recalcule** el censo y ponga rojo todo documento **fuera del baseline** que supere el umbral (R178.4); y que siga declarado lo que **no se traduce** (R170.5). El censo de la ronda 98, **medido sobre prosa**: **992 documentos**, **942 por encima del umbral 0,0005** (**375,8 h** de deuda publicada), **58 sin una sola tilde**. Medir prosa y no todo el texto salió de un defecto que el propio instrumento encontró: el ADR que lista las dieciocho secuencias las **cita**, y contadas como prosa ponían en rojo a los dos documentos que describen la regla; sin quitar bloques e `inline code`, el censo era 990/952/442,2 h. Siete rojos demostrados en `scripts/rojo-reglas-v98.py`: autoprueba en verde, autoprueba con tildes, baseline sin sello, baseline editado a mano, baseline que puede crecer, documento en español fuera del baseline y el inventario vacío. |
| 157 | **Retirar una categoría no sube la cobertura** (Regla 179). | `python scripts/check-rules.py --solo-cobertura-denominador` exige que `examples/cobertura-denominador-v98.json` publique el **denominador que el banco declara** (7), que una categoría retirada **cuente como no cubierta y siga en el denominador**, que toda retirada lleve su **ADR** con sus **tres cifras** —la nota de la categoría, el techo del instrumento y la cobertura antes y después, que tienen que ser **la misma**—, que la cobertura publicada **cuadre con cubiertas/totales**, que nadie retire una categoría en la ronda en que mide su cobertura, y que la hoja ciega **no se rellene sola** (R125). El caso que cierra: `creatividad` con **0,2190** y techo **0,6000** contra umbral **0,7000**, así que ninguna respuesta puede aprobar; retirarla habría dado `6/6 = 1,0000` y **+0,2858 puntos aparentes**. Siete rojos demostrados: bajar el denominador, retirar sin ADR, sin las tres cifras, que la retirada suba la cobertura, retirar en la ronda de la medición, una cobertura que no cuadra y una hoja rellenada por el sistema. |
| 158 | **El control del idioma abre lo que el repositorio tiene** (Regla 180). | `python scripts/check-rules.py --solo-alcance-del-idioma` exige que `examples/alcance-idioma-v99.json` publique `documentos_abiertos_por_el_check` con **una entrada por check** y ninguna en **cero** —un control que abre cero documentos no comprueba nada—, que `documentos_declarados_traducidos` exista para tener contra qué comparar, y que el número de R178 **se recuente** con `git ls-files *.md`: un artefacto que se cree a sí mismo no ha medido nada. El defecto que cierra: el prompt supone que R170 **y** R178 abren dos documentos; medido, **R178 abre los 1 008** (`_idioma_por_vocabulario` → `_documentos_en_espanol` → `git ls-files`) y **R170 abre 1**, leído de `traduccion-v96.json` por retroceso y con un censo de la ronda 96. Lo que faltaba no era abrir más: era **publicar el número**. Rojo demostrado con `documentos_abiertos_por_el_check.R178 = 0`. |
| 159 | **Un lote declara su tamaño ANTES de empezar** (Regla 181). | `python scripts/check-rules.py --solo-tamano-del-lote` exige que cada lote de `examples/lotes-v99.json` lleve `documentos_declarados` y `palabras_declaradas` antes de traducir, que ninguno haya traducido **más** documentos de los que declaró —si los necesita, se parte en dos con su `propuesta_con_ADR`— y que la **suma de los lotes sea el total declarado**, comprobada con un entero. El defecto que cierra es el de la ronda 97, que declaró las generaciones en una fase, las ejecutó en otra y publicó **562 sobre 460**. Los siete lotes se miden del árbol y son **disjuntos por construcción**: un pathspec de git es recursivo, así que la primera versión hizo que `lote5` se tragara el árbol entero y contó **2 194** documentos donde hay 1 205 —y la identidad de R181 pasaba igual, porque los dos lados salían del mismo conjunto equivocado. Rojo demostrado con `documentos_traducidos 9 > declarados 4`. |
| 160 | **Traducir un documento toca su check en el mismo commit** (Regla 182). | `python scripts/check-rules.py --solo-check-en-el-mismo-commit` exige que cada check tocado por un lote lleve su **ruta**, su **bandera** y su **`rojo_demostrado: true`** —se repuso la cadena vieja y falló—, y que el recuento de banderas únicas **no baje** del suelo que publica el artefacto de alcance. El defecto que cierra: `check-rules.py` busca literales en español y `check_metrics.py` compara plantillas literales sobre `README.md`, `STATUS.md`, `docs/targets.md` y `docs/roadmap.md`; traducir uno sin tocar su check lo pone **rojo**, o peor, **verde falso**, porque la cadena deja de encontrarse y su condición de fallo no se dispara. La ronda lo reprodujo sola: traducir las cabeceras de `presupuesto-v99.md` puso R124 rojo al minuto, buscando `generaciones`, `celulas`, `estimado` y `real`. Rojo demostrado con un check tocado sin `rojo_demostrado`. |
| 161 | **Una traducción no es una reescritura** (Regla 183). | `python scripts/check-rules.py --solo-traduccion-sin-reescritura` exige que un lote **cerrado** publique `numeros_distintos` y `apariciones` **para el original y para el traducido** —dos cifras, no una—, que `multiconjunto_identico` sea `true`, y que viaje el **comando** con el que se extrajeron. El defecto que cierra: el diff de una traducción es gigantesco y **oculta cambios de cifra**; un `git diff -w` sobre un traducido no sirve. Si el multiconjunto difiere, el lote se revierte y se publica el motivo. Rojo demostrado con `multiconjunto_identico: false`. |
| 162 | **Toda cifra de velocidad declara su backend** (Regla 184). | `python scripts/check-rules.py --solo-backend-declarado` exige que el artefacto de velocidad publique `backend`, `n_gpu_layers` y `vram_disponible_mib`; que `backend` sea uno de los que el motor sabe ejecutar —un backend inventado no se puede medir—; que un backend acelerado lleve **capas en la tarjeta** (cero capas es una CPU con un nombre caro) y **VRAM disponible**. El defecto que cierra: doce rondas publicaron `throughput` sin decir sobre qué se midió, y el perfil decía `acelerado` mientras el binario decía `CPU`, sin que nada obligara a que las dos frases se encontrasen. La ronda 94 publicó **16,5449 tokens/s** y el artefacto no permitía saber si eran de CPU o de GPU. **Lo que no comprueba**: que el backend declarado sea el que de verdad corrió — eso lo prueba el A/B de la fase 13 y el `--list-devices` del binario; aquí se comprueba que la cifra **viaja con su contexto**. |
| 163 | **El veredicto nombra su instrumento** (Regla 185). | `python scripts/check-rules.py --solo-veredicto-con-instrumento` exige que el veredicto publique `instrumento` con el fichero o el comando que lo produce, que ese fichero **exista**, y que si el texto afirma algo sobre **el binario** el artefacto declare `generaciones >= 1`: una afirmación sobre lo que el binario responde exige que el binario haya respondido algo. El defecto que cierra es el del prompt 62 en forma de regla — cuatro capacidades «enviadas» y solo una en el camino de la petición — y el de la ronda 87, que publicó tres veredictos citando un número y no de dónde salía. Un veredicto sin instrumento no se puede reproducir, así que no se puede falsar (R75). |
| 164 | **La puerta declara sus corridas** (Regla 186). | `python scripts/check-rules.py --solo-corridas-de-la-puerta` exige que `examples/corridas-puerta-v99.json` publique `corridas_de_la_puerta` con **una entrada por corrida**, que cada una declare `pasos`, `sin_rust`, `sin_python` y `fast`, que una corrida con `fast` haga **menos pasos** que una sin la bandera —si son iguales, la bandera no salta nada y no significa lo que dice— y que la corrida citada como buena **no lleve `fast`**. El defecto que cierra: la ronda 88 publicó un `EXIT=0` que venía de una corrida con `HECATE_FAST=1`, es decir, de una puerta a la que le faltaba un paso, y el log era verde sin que la puerta hubiera pasado. Prohibir la variable en el push no se puede auditar después; declarar la corrida sí. |
| 165 | **Un ahorro se mide contra la trama entera** (Regla 187). | `python scripts/check-rules.py --solo-bytes-de-la-trama` exige que el artefacto publique `bytes_de_la_trama` y `bytes_ahorrados`, que el ahorro **quepa** en la trama —un ahorro mayor que lo ahorrado es una medida con dos denominadores— y que el porcentaje publicado se **recalcule** desde los dos enteros y coincida. El defecto que cierra es el que R176 cerró para los costes y la ronda 80 para la cobertura: un cociente cuyo denominador se elige después de ver el numerador. Un payload que baja de 900 a 300 bytes en el campo que se mira es «−66 %» sobre ese campo y «−3 %» sobre la trama, y las dos frases son ciertas; la que vale es la que se declaró antes. |
| 166 | **Una capacidad declarada no enruta** (Regla 188). | `python scripts/check-rules.py --solo-declarado-no-enruta` exige que `examples/backend-declarado-v99.json` declare `r188_declarado_no_enruta` con `regla`, `donde_vive`, `la_linea_que_lo_hace` y `que_hace_la_excepcion`; que **ni el artefacto ni su raíz** digan `enruta_un_campo_declarado: true`; y que la guarda `is_trustworthy()` siga en `crates/core/mesh-orchestrator/src/backend_selector.rs`. **Este paso es una restauración, no una regla nueva**: el check se perdió en un `git checkout -- .` al cerrar la ronda 99 y el acta de la fase 16 lo daba por presente. Se detectó al abrir la ronda 100. Es quinta y última aparición del mismo patrón —un control que existe en el documento y no en el árbol— y la primera que se encontró en la puerta misma. |
| 167 | **El lote se cuenta por documentos que cruzaron el umbral** (Regla 189). | `python scripts/check-rules.py --solo-cruce-del-umbral` exige que `examples/lotes-v100.json` publique, por lote, `por_encima_antes`, `por_encima_despues` y `documentos_que_cruzaron`; que no se cruce más de lo que se tradujo —`documentos_que_cruzaron <= documentos_traducidos`— y que un lote cerrado con cruces **baje** el censo. El defecto que cierra: traducir un documento y volverlo a medir con el mismo ratio es posible dejando los términos en español, así que **un lote que no cambia el censo no se ha traducido, se ha revisado**. La ronda 99 declaró siete lotes y publicó cero traducidos mientras el censo seguía en 942. |
| 168 | **Todo cero declara su clase** (Regla 190). | `python scripts/check-rules.py --solo-clase-del-cero` exige que `examples/ceros-v100.json` publique una entrada por item en estado cero, que cada una declare `clase_del_cero` en {`por_construccion`, `retirado_por_su_control`, `medido_y_cero`}, y que el `techo_alcanzable` **nombre** los ceros que excluye. El defecto que cierra: el tablero publica tres ceros con el mismo aspecto —`cobertura_coste` 4,00 que no existen, `coherencia` 3,00 retirados por su control negativo, `versatilidad` 2,00 que sí se cobran— y sumarlos da 7,00 de techo falso que enmascara el único que se puede mover. Un cero por construcción y un cero medido no son el mismo hecho y no se leen igual. |
| 169 | **Un cuello se mide con el recurso ocioso al lado** (Regla 191). | `python scripts/check-rules.py --solo-recurso-ocioso` exige que si el artefacto nombra `cuello`, viaje `utilizacion` con `gpu_pct`, `cpu_pct`, `ram_pct` y `metodo`; y que si no la lleva, el campo se llame `candidato` y no `cuello`. El defecto que cierra: doce rondas llamaron cuello a cosas cuya utilización nunca se midió. Con GPU, que el arnés sea el cuello y que la tarjeta esté ociosa entre peticiones **se ven igual en un cronómetro** y se tratan distinto: el primero se paga optimizando software, el segundo comprando ocupación. |
| 170 | **El laboratorio declara reparto y sobrecoste** (Regla 192). | `python scripts/check-rules.py --solo-laboratorio` exige que cada brazo de `examples/laboratorio-v100.json` publique `tokens_s_individual`, `tokens_s_agregado`, `n_celulas`, `reparto` y `sobrecoste_pct`. El defecto que cierra: «correr modelos en paralelo» puede **bajar** el agregado, porque dos procesos compitiendo por la misma VRAM y el mismo bus se reparten un recurso ya saturado. Publicar el agregado sin el individual esconde exactamente eso, y es la forma más fácil de que un laboratorio de cuatro silicios produzca un número que sube por el motivo equivocado. |
| 171 | **El censo de lo escrito y no cableado** (Regla 193). | `python scripts/check-rules.py --solo-modulos-huerfanos` exige que `examples/huerfanos-v100.json` publique `modulos_huerfanos` **aunque sea cero**, y que cada módulo lleve `ruta`, `simbolo`, `llamadas_fuera` y un veredicto de los tres permitidos —`cablear`, `retirar_con_ADR`, `declarar_API`—. El defecto que cierra: la ronda 92 ganó +4,77 puntos cableando una línea que ya existía y desde entonces nadie volvió a preguntar cuántos módulos más están así. La bandera se llama `--solo-modulos-huerfanos` y **no** `--solo-huerfanos` porque esa ya existía para R29; se comprobó ejecutando las dos, porque dos reglas con una bandera significa que una no corre nunca. |
| 172 | **La utilización no publica `null` de un recurso que trabaja** (Regla 194). | `python scripts/check-rules.py --solo-utilizacion-no-nula` exige que `examples/utilizacion-v100.json` publique `gpu_pct_mediana`, `cpu_pct_mediana` y `ram_pct_mediana` con **nombre propio**, y que un `null` solo sea legal con `ausente_porque` —el recurso no existe—. El defecto que cierra: la ronda 100 midió la GPU y publicó `gpu_pct_mediana: null` **mientras la tarjeta decodificaba al 95 %**; `_gpu_uso()` y `_cpu()` publicaban su porcentaje bajo la misma clave `pct`, el segundo spread borró al primero y el filtro que buscaba un `int` encontró un `float`. Una colisión de clave que borra una medida es peor que una clave ausente, porque la ausente se nota. |
| 173 | **La curva lleva su repetición y su resolución** (Regla 195). | `python scripts/check-rules.py --solo-curva-con-resolucion` exige que **cada punto** de `examples/concurrencia-v100.json` publique `repeticiones`, `mediana` y `delta_minima`, y que un punto con menos de tres repeticiones se publique como `un_punto` y **no afirme un factor**. El defecto que cierra: la ronda 100 midió **3,834×** de 1 a 8 peticiones en vuelo con **una sola corrida por nivel**; es su hallazgo más valioso y no tiene resolución declarada, porque un punto único no distingue 3,834× de 3,2×. |
| 174 | **Un control degenerado no cobra el eje** (Regla 196). | `python scripts/check-rules.py --solo-control-degenerado` exige que un eje con `senal_real` y `senal_con_barajado` **ambas cero** declare `control_degenerado: true` y que su margen **no cuente en el techo cobrable** mientras el control no se ejercite. El defecto que cierra: `eje-versatilidad-v87.json` publica `senal_real: 0.0`, `senal_con_barajado: 0.0`, `caida: 0.0` y `entra_en_la_formula: true`; con señal cero el control **no distingue nada** porque no hay nada que barajar, así que R121 no puede ni evaluarlo. Un control que existe y no gobierna no es un control. |
| 175 | **El cociente declara las condiciones de sus dos términos** (Regla 197). | `python scripts/check-rules.py --solo-cociente-de-condiciones` exige que toda predicción derivada de un cociente publique **el modelo, la longitud de la respuesta y el back-end de cada término**; si los tres no coinciden, se publica como `orden_de_magnitud` y su falsación no cuenta como falsación del mecanismo. El defecto que cierra: la ronda 100 abrió con «el arnés pasará del 10 % al 53,8 %» y midió **10,8 %**; el 53,8 % salía de `324,00 ms / 10,4945`, donde el dividendo era el `t_inferencia` de la era CPU para ~20 tokens y el divisor se midió en **otro modelo**. Un cociente de dos medidas tomadas en condiciones distintas no predice una tercera. |
| 176 | **Un defecto que cuelga se cierra con el test que lo reproduce** (Regla 198). | `python scripts/check-rules.py --solo-test-del-cuelgue` exige que todo defecto marcado `puede_colgar` en `examples/juez-v101.json` publique `test_que_lo_reproduce` y `rojo_demostrado: true`. El defecto que cierra: `embedding_judge_rpc.rs` hace E/S bloqueante bajo un `std::sync::Mutex` y `read_exact` **sin plazo**, y `spawn_blocking` aparece **0 veces** en `ingress.rs`; un sidecar colgado retiene el candado y el nodo deja de contestar, `/health` incluido. Ninguna ronda lo cerró porque ninguno de sus tests se cuelga: pasan todos con un sidecar sano. |
| 177 | **Una capa que se dispara siempre declara su tasa** (Regla 199). | `python scripts/check-rules.py --solo-tasa-de-disparo` exige que cada lectura de la capa 5 publique `disparos`, `oportunidades` y su `tasa_de_disparo` **recalculada**, y que un 100 % vaya con al menos otra lectura con la que contrastarlo. El defecto que cierra: la capa 5 dispara **840 de 840** y no envía **ninguna** petición al par, y ninguna ronda lo había medido. Una tasa escrita a mano es una cifra; un cociente entre dos enteros es un control. |
| 178 | **Un umbral se justifica contra su distribución** (Regla 200). | `python scripts/check-rules.py --solo-umbral-contra-su-distribucion` exige el percentil que el umbral ocupa en la nota que lo recibe, su clase **derivada** —`mal_calibrado` por encima del 90 o por debajo del 10— y las celdas mal calibradas **nombradas**. El defecto que cierra: `UMBRAL_REVISION = 0.7` cae en el percentil **94,29** de `smollm2-135m` y en el **60,00** de `llama-3.2-3b`, así que un absoluto está mal puesto en una celda y bien en otra; el promedio del pool (75,60) esconde las dos cosas. |
| 179 | **Un AUC publica intervalo, tasa positiva y umbral previo** (Regla 201). | `python scripts/check-rules.py --solo-auc-con-intervalo` exige que todo objeto con `auc` —en la raíz, anidado o dentro de una lista— lleve también `intervalo`, `tasa_positiva_del_banco` y `umbral_declarado_antes`. El defecto que cierra: una ronda puede publicar `AUC 0,8021` y ese número es indistinguible de uno que alguien eligió; sin intervalo no se sabe si 0,65 está fuera, y sin umbral previo no se sabe si se eligió después de ver la curva. |
| 180 | **Una rama se integra con ticket y dueño** (Regla 202). | `python scripts/check-rules.py --solo-integracion-de-tests` exige que el acta de integración publique `tests_integrados`, `tests_retenidos` y `tests_sin_costura`, y que **cada test retenido** lleve su ticket y su dueño. El defecto que cierra: `codebis-101` trae **16 tests** y **8 reproducen defectos que el código vigente no ha cerrado**; fusionarla entera rompe la puerta, y fusionar solo los verdes deja los otros ocho en una rama que nadie va a mirar. |
| 181 | **Un eje retirado no vuelve gratis** (Regla 203). | `python scripts/check-rules.py --solo-eje-retirado` exige que el eje retirado declare `desenlace: artefacto`, que **no** se esté cobrando, que su ADR lo nombre y que reabrirlo exija un banco nuevo. El defecto que cierra: `versatilidad` se retiró porque su señal real era **negativa** y la barajada no era cero, y la tentación de la ronda siguiente es «probemos otro banco» y volver a cobrar los 2,00. Reabrir con el mismo banco es re-medir una falsación (R14). |
| 182 | **Confidence travels in the contract.** | `python scripts/check-rules.py --solo-confianza-en-el-contrato` demands the optional `confianza` of the contract and its two tests: two different answers publish two different values, and an answer without logprobs publishes `null`, never 0,5. |
| 183 | **The pool document says what the pool says.** | `python scripts/check-rules.py --solo-pool-documentado` demands one row of `docs/operations/pool-v103.md` per cell of `examples/pool-v103.json`, equal field by field, and the same counts. |
| 184 | **Two cells that say the same thing are not two** (Rule 204). | `python scripts/check-rules.py --solo-celulas-duplicadas` demands the threshold declared before the measurement, every pair at or above it listed, and both cells marked `redundante_con` in the pool. An expert overlap that was not measured says why. |
| 185 | **A cell is in the pool only with a handler** (Rule 205). | `python scripts/check-rules.py --solo-pool-con-handler` runs the pool validator: closed vocabularies, a handler for the cell's type on its runtime, a dated route of four fields for every cell that is declared and not verified. |
| 186 | **The pool publishes its diversity** (Rule 206). | `python scripts/check-rules.py --solo-diversidad-del-pool` demands `tipos`, `arquitecturas` and `marcas` as counts, and refuses a pool that lowers any of them against the one it replaces without naming an ADR. |
| 187 | **An aggregation publishes what it fires** (Rule 207). | `python scripts/check-rules.py --solo-expertos-disparados` demands `celulas_disparadas`, `celulas_que_aportaron` and `expertos_disparados` in every variant of the composition, and refuses more contributing cells than fired ones. |
| 188 | **A consultation ceiling carries its curve** (Rule 208). | `python scripts/check-rules.py --solo-techo-de-consulta` demands the function of the disagreement in the runtime, a curve of two or more sizes, the constant the curve justifies, and that the curve was measured with the architectures the pool declares today: when they change, it has expired. |
| 189 | **A branch is merged or cut, not parked** (Rule 209). | `python scripts/check-rules.py --solo-una-rama` counts `refs/heads` and refuses more than one branch besides `main`. |
| 190 | **The ablation of experts is about the cell** (Rule 210). | `python scripts/check-rules.py --solo-ablacion-por-celula` demands that every `examples/ablacion-expertos-*.json` declares `alcance: celula` and `afirma_sobre_el_tejido: false`, and that a proposal carries its five fields. |
| 191 | **The formula's round is read from the tree** (Rule 211). | `python scripts/check-rules.py --solo-reloj-de-la-formula` refuses the literal `RONDA_ACTUAL = <number>`, demands `examples/ronda-vigente.json` with a positive round whose version equals `Cargo.toml`, demands that round has a ledger, demands `compute-capacity.py --json` publishes the same `ronda_actual`, and refuses any item whose `ronda_de_medicion` is later than the current round, naming it with both figures. |
| 192 | **No axis enters the formula by omission** (Rule 212). | `python scripts/check-rules.py --solo-declaracion-del-eje` demands that every artifact `ARTEFACTOS_DE_EJE` reads declares `entra_en_la_formula` as a boolean —absence is red, naming the file— and that a `true` carries a `control_negativo` with `senal_real`, `senal_con_barajado`, `caida` and a `desenlace` that is not `artefacto`. |
| 193 | **A retired axis is retired in its artifact** (Rule 213). | `python scripts/check-rules.py --solo-retirada-en-el-artefacto` demands that an artifact declaring `retirada` ids its ADR, that the ADR exists in `docs/adr/`, and that its `entra_en_la_formula` is `false`; a retired axis that still declares `true` is named with the axis and the ADR. |
| 194 | **A figure is charged with the current instrument or not charged** (Rule 214). | `python scripts/check-rules.py --solo-instrumento-retirado` recomputes the formula, reads the `juez` of each item's source artifact, and refuses any item charged with a retired judge; an item citing `examples/retirados-v102.json` must publish its interval and its verdict in the source. |
| 195 | **The machine item counts machines, not documents** (Rule 215). | `python scripts/check-rules.py --solo-maquina-cuenta-maquinas` writes a document with a real `uname -a` into a temporary directory, copies it, and requires `nodos_fisicos()` **not** to rise; it also requires `nodos_fisicos()` to equal the census's `maquinas` (not its `documentos`) and every file the source names to exist, with absent candidates declared as absent. |
| 196 | **The document a new agent reads is checked against the tree** (Rule 216). | `python scripts/check-rules.py --solo-documento-del-agente` reads the `<!-- estado -->` block of `.github/copilot-instructions.md` and compares its version, capacity, four gate numbers, last rule and retired axes with `metrics.json`, `real-progress.md`, `verify.sh` and the axis artifacts, naming both figures on any mismatch; it also requires the rules to be one per line and ascending, and the file to stay under 14 KiB. |
| 197 | **A superseded artifact without a written reason is red** (Rule 217). | `python scripts/check-rules.py --solo-superado-con-motivo` requires every `examples/eje-*.json` that declares `superado_por` to declare a non-empty `superado_motivo` other than the `(sin motivo escrito)` sentinel, **and** recomputes the formula to prove it no longer publishes that sentinel — the second clause catches a superseded artifact the census did not see. |

Los pasos **158–161** son las cuatro reglas de la ronda 99, y las cuatro se demuestran en rojo a la vez
con `python scripts/rojo-reglas-v99.py`: rompe el artefacto, exige el rojo, restaura y exige la vuelta a
verde. Un check que nunca se ha visto fallar es indistinguible de un check que no hace nada, y este
repositorio ya pagó tres veces por dar esa diferencia por sabida.

Los pasos **133–137** existen por el defecto más caro de la ronda 92: se publicó un trade —acortar
la instrucción cuesta 0,0596 de nota y ahorra 67 tokens— medido sobre un brazo que **truncaba** las
respuestas al llegar al tope de `max_tokens`. Un brazo truncado no compite en las mismas
condiciones: el coste es menor por una razón que no es la que se atribuye (el modelo dejó de
escribir, no escribió menos), y la nota cae por el corte, no por la instrucción. El contrato tenía
tres parámetros y solo se verificaba uno. Los cinco pasos no re-miden el número: impiden que se
vuelva a publicar sin que se vea el corte, la unidad y el sesgo.

Y los pasos 100–120 existen por una razón que no es técnica: **un proceso que impide trabajar se
abandona**. Los 99 anteriores medían el sistema y la verdad de lo que se dice de él; estos catorce
miden **si el instrumento de medida y el proceso que lo ejecuta se sostienen**:

- **100** y **105** atacan el coste: 25–45 h de espera por ronda es lo que hace que las fases caras se
  hagan con prisa. La puerta pasa a verificar un árbol **inmóvil** y a ejecutarse **seis** veces en
  vez de sesenta.
- **101** impide que la fórmula elija el número que le conviene cuando hay dos del mismo concepto.
- **102** cierra dos rondas seguidas cerrando con `medido: false` por «no cabe en la ronda».
- **103** separa lo que el sistema puede construir (el instrumento) de lo que solo puede poner una
  persona (la etiqueta).
- **104** declara **cuánto** mueve un paso mínimo de cada eje, para que ninguna ronda futura afirme un
  movimiento que su instrumento no distingue.

Los pasos 49–58 existen por una razón distinta de la de 43–48: **el proyecto podía publicar cifras
que no se sostenían**. Los 48 primeros miden el sistema; estos diez miden **si lo que se dice del
sistema es verdad**:

Y los pasos 59–63 existen por una razón más incómoda todavía: **el proyecto podía reproducir un
efecto que solo existía porque el banco se construyó sabiendo el resultado**. Los cinco miden la
construcción del instrumento, no el sistema: un banco ciego es el único que puede distinguir un
descubrimiento de un artefacto, y solo si está sellado antes de mirar.

- **49** separa lo que aporta unir células de lo que aporta sumarlas, que es la diferencia entre
  intersticio y agregado.
- **50** obliga a publicar la banda dura además de la blanda. La ronda 76 publicó `6/40` en la 0,60 y
  `0/40` en la 0,70, y las dos eran ciertas.
- **54** es la que faltaba y la más incómoda: hasta la ronda 77 el banco compuesto no entraba en la
  fórmula, así que el trabajo científico valía **0,00 puntos por construcción**.
- **55 y 57** existen porque las dos cosas que más fácil se publican mal son la reproducción de un
  efecto y el ruido de un instrumento.
- **58** impide añadir células por entusiasmo: entran con tres condiciones medidas o no entran.

Los pasos 43–48 existen por una razón concreta y distinta de la de 31–36: **el proyecto podía
desviarse sin que ninguna regla lo notara**. Las 42 anteriores miden el sistema —latencia, tests,
capacidad, tickets—, pero ninguna comprobaba que lo medido fuera **el objetivo**. Un orquestador con
51 tickets cerrados, capacidad al 90 % y cero huérfanos pasaría los 42 pasos y no sería HECATE. Los
seis nuevos son los que lo impiden:

- **43** fija el objetivo en un ADR que se lee antes que ningún otro.
- **44 y 46** obligan a medir la emergencia en un banco donde sea medible, y a contestar sí o no.
- **47** impide que «inteligencia colectiva» sea un eslogan: el híbrido dinámico tiene que ganar al
  especialista fijo y al multipotencial, o la emergencia no existe.
- **45** impide re-medir la tesis falsada buscando el número que conviene.
- **48** impide que una cifra de capacidad se escriba a mano: en el prompt 75 una estimación a ojo se
  equivocó por un factor de 200.

Los pasos 31–36 existen por una razón concreta: el prompt 73 encontró **cuatro defectos de
instrumento** que ningún test cubría, y los cuatro tenían la misma forma —un número plausible que no
medía lo que decía medir—. El ADR 0068 los convierte en cinco reglas. El paso 36 es el que impide
que las cinco se conviertan en decoración: sin él, un `return True` mal puesto en cualquiera de
ellas pasaría inadvertido durante toda la vida del proyecto.

Los pasos 37–48 hacen lo mismo con la deriva de la ronda 75: seis rondas dejando entre 15 y 30
tickets abiertos con la métrica sin subir. Los pasos 38, 39 y 40 están diseñados con **dos ramas
comprobables** —el artefacto existe y es correcto, **o** el ticket está declarado
`propuesta_con_ADR`— para que sepan fallar hoy y se vuelvan estrictos solos cuando llegue el
artefacto. Un check que devuelve verde mientras el fichero no exista es el adorno que la Regla 49
prohíbe.

Los pasos 27–48 **no** entran bajo `SKIP_PYTHON`: miden documentos y comprueban la integridad de la
métrica, igual que la puerta de métricas, y un commit que solo toca documentación es justo el que hay
que vigilar.

> **Los recuentos de tests no se escriben aquí.** Están en `examples/metrics.json`, que es la
> fuente única, y el paso 15 falla si este documento o cualquier otro dice otro número. La tabla
> anterior los citaba a mano y llevaba releases desfasada.

Los lints de Rust no son opcionales: el workspace declara
`[workspace.lints.rust] unsafe_code = "forbid", missing_docs = "deny"` y
`[workspace.lints.clippy] all = "deny"`. Un `#[allow]` sin justificación se detecta en
revisión.

El paso 16 merece una aclaración: comprueba el laboratorio **sin ejecutarlo**, porque la
verificación obligatoria tiene que funcionar en una máquina sin Docker. Que los contenedores
arranquen y que los siete pasos del failover pasen **no** está verificado aquí, y así se declara
en [`docs/benchmarks/docker-lab.md`](benchmarks/docker-lab.md).

Salida esperada:

```text
HECATE · verificación local
  raíz:   /ruta/a/HECATE
  rama:   main
  commit: 1a2b3c4
  python: .venv/bin/python (Python 3.14.6)
  cargo:  cargo (cargo 1.99.1 (5f94df478 2026-08-27))

[1/48] ruff check · lint del plano de datos
  ✔ sin avisos de lint
[4/48] pytest · suite del plano de datos (mínimo 70 %)
  ✔ 771 tests de Python en verde
[8/48] cargo fmt --check · formato de Rust
  ✔ formato consistente
[10/48] cargo test · suite del plano de control (Rust + Tokio)
  ✔ tests de Rust en verde
[15/48] métricas · las cifras publicadas coinciden con el recuento
  ✔ STATUS, README, CITATION, CHANGELOG y roadmap dicen lo mismo que metrics.json
[19/48] bar oficial · el juez activo no puede perder contra la constante
  ✔ el juez en el camino gana a la constante
[22/48] progreso real · el documento coincide con el cálculo
  ✔ progreso 36.56 % (documento 36.56 %, tolerancia 2)
[23/42] reglas · ADR 0040, cero stubs y puertas que no se erosionan
  ✔ las once reglas del ADR 0040 en verde
[24/42] backlog · quince abiertos como máximo, con dueño y fecha
  ✔ el backlog cabe, y cada abierto declara dueno, fecha y criterios
[25/42] inventario · cero tickets huérfanos, cada uno con su evidencia
  ✔ ningún ticket huérfano y todos los verificadores pasan
[26/42] capacidad · el documento coincide con el cálculo de la Regla 33
  ✔ capacidad 58.95 % (documento 58.95 %, tolerancia 1)
[27/42] capacidad · sube al menos dos puntos frente al release anterior (R38)
  ✔ la capacidad sube lo que la Regla 38 exige
[28/42] latencia · seis numeros, cinco capas y overhead que cuadra (R39 y R44)
  ✔ seis numeros, cinco capas y overhead coherente
[29/42] inteligencia · tres puntos con sus cuatro componentes (R40)
  ✔ I(1), I(2) e I(3) con sus cuatro componentes y los pesos sumando 1
[30/42] casuisticas · veinte escenarios, ninguno medido en rojo (R43)
  ✔ veinte escenarios, cada uno con su procedencia declarada
[31/42] integridad · ningun umbral imposible se ignora (R46)
  ✔ cada umbral imposible tiene su fila en el ADR con cifra nueva
[32/42] integridad · los medidores calientan antes de contar (R47)
  ✔ los cinco medidores declaran calentamiento y el registro lo dice
[33/42] integridad · el A/B se intercala por mejora (R48)
  ✔ los dos arneses miden la base junto a cada palanca
[34/42] integridad · la metrica no reparte un resto (R49)
  ✔ las cinco capas declaran su procedencia y ninguna es un resto
[35/42] integridad · la ronda anterior cerro al 85 % o esta se declara de estabilizacion (R50)
  ✔ el cierre de ronda esta declarado y se respeta
[36/42] integridad · las cinco reglas anteriores saben fallar (control negativo)
  ✔ cinco de cinco saben fallar
[37/42] cierre · cada ticket del prompt esta cerrado, falsado o con ADR (R51)
  ✔ 0 tickets en estado prohibido; las propuestas tienen ADR con los cinco campos
[38/42] pareto · la tesis se mide con frontera, no con dominancia (R52)
  ✔ el informe habla de frontera, no de dominancia
[39/42] perfil · el perfil usa el mismo juez, latencia y sin fuga (R53)
  ✔ perfil y evaluacion con el mismo instrumento
[40/42] especializacion · especializado vs multipotencial, medido (R54)
  ✔ las seis dimensiones con su ganador declarado
[41/42] horas · cada ticket ejecutado declara estimado, real y desvio (R55)
  ✔ estimado, real y desvio por ticket ejecutado
[42/42] estimacion · el hardware tiene fecha y se revisa cada ronda (R56)
  ✔ la estimacion de hardware declara ronda, semanas y fecha

TODO EN VERDE — plano de datos (Python) y plano de control (Rust) verificados
```

### Variables de entorno

| Variable | Por defecto | Uso |
| --- | --- | --- |
| `PYTHON` | autodetección (`.venv`, `python3`, `python`) | Forzar un intérprete concreto. |
| `CARGO` | `cargo` (con `~/.cargo/bin` añadido al `PATH`) | Forzar un `cargo` concreto. |
| `COVERAGE_MIN` | `70` | Umbral de cobertura exigido por pytest. |
| `MIN_DOC_BYTES` | `200` | Tamaño mínimo aceptado por documento. |
| `SKIP_RUST` | `0` | `1` omite los pasos del plano de control y el chequeo de toolchain: quedan **192**. |
| `SKIP_PYTHON` | `0` | `1` omite los pasos del plano de datos: quedan **190**. Con los dos a `1`, quedan **185** (197 − 5 − 7, derivado por `verify.sh`). |
| `HECATE_FAST` | vacío | `1` salta los tests de más de 120 s (modo rápido local; con `VERIFY_HOOK=1` la puerta aborta, Regla 127). |
| `VERIFY_HOOK` | vacío | Si está definida, imprime los milisegundos de cada paso. Es lo que permite responder «por qué tarda» con una columna en vez de con una suposición. |

Ejemplos:

```bash
COVERAGE_MIN=85 ./scripts/verify.sh
PYTHON=/usr/bin/python3.12 ./scripts/verify.sh
SKIP_RUST=1 ./scripts/verify.sh          # solo plano de datos
SKIP_PYTHON=1 ./scripts/verify.sh        # solo plano de control
SKIP_RUST=1 SKIP_PYTHON=1 ./scripts/verify.sh   # solo SCM y documentación
HECATE_FAST=1 ./scripts/verify.sh        # local: salta los tests de más de 120 s (nunca en el push)
```

### Códigos de salida

- `0`: todo en verde.
- `1`: algún paso ha fallado (el mensaje indica cuál: `VERIFICACIÓN FALLIDA (código 1,
  paso 3/21)`).
- `101`: fallo de `cargo` (compilación, clippy o test). El paso indica cuál.
- `127`/mensaje de intérprete: no se encontró Python o `cargo`; exporta `PYTHON=...` /
  `CARGO=...`.

## 4. `scripts/install-hooks.sh`

> **Aviso medido el 2026-11-02: el hook NO estaba instalado.** En
> `C:/Users/josep/Projects/hecate-git/hooks/` solo habia ficheros `.sample`: el `pre-push`
> real no existia, asi que **ningun push de esa temporada paso por esta puerta**. Se detecto
> porque un push de documentacion tardo segundos en vez de minutos. La causa encaja con el
> incidente del gitdir recreado desde GitHub: al clonar de nuevo se pierden `hooks/` e
> `info/exclude`, que son locales y no viajan en el repositorio. Reparado con
> `./scripts/install-hooks.sh --force`, y comprobado que el hook instalado invoca
> `scripts/tag-guard.sh` y `scripts/verify.sh`.
>
> **Comprobacion que hay que hacer al empezar a trabajar**, no al final:
> `ls C:/Users/josep/Projects/hecate-git/hooks/ | grep -v sample` tiene que listar `pre-push`.
> Si solo hay `.sample`, la Regla 2 no se esta aplicando y la unica puerta depende de que
> alguien se acuerde de lanzarla a mano.

```bash
./scripts/install-hooks.sh            # instala o reinstala el hook
./scripts/install-hooks.sh --force    # sobrescribe un pre-push ajeno (guarda .bak)
./scripts/install-hooks.sh --remove   # desinstala el hook
```

Escribe `.git/hooks/pre-push` (o `core.hooksPath` si está configurado) con este
comportamiento:

1. Localiza la raíz del repositorio.
2. Guarda en un temporal las líneas que git pasa por stdin. Hacen falta **dos** consumidores
   —el guardián de etiquetas y el cálculo de qué planos se han tocado— y un flujo no se lee
   dos veces: leerlo mal deja al segundo con una entrada vacía que parece «no hay nada que
   verificar».
3. Ejecuta `scripts/tag-guard.sh`: rechaza publicar una etiqueta `vX.Y.Z` que no apunte al
   commit publicado (o a un ancestro suyo, para permitir recolocar una etiqueta histórica).
4. Calcula **qué planos ha tocado el push** comparando la base con la punta, y apaga el que
   no ha cambiado. Es conservador a propósito: una referencia nueva, un borrado, un
   `git diff` que falle o una lista vacía dejan los dos planos encendidos.
5. Verifica que `scripts/verify.sh` es ejecutable y lo ejecuta con `SKIP_PYTHON`,
   `SKIP_RUST` y `VERIFY_HOOK=1`. Si falla, **aborta el push**.

## 4.bis Por qué el push de documentación no recompila Rust

Verificar los dos planos en cada push significa compilar el workspace para publicar un cambio
de una coma en un `.md`. Eso paga dos veces por una garantía que ya se pagó: si el push no
toca `crates/`, el árbol de Rust es **el mismo** que ya pasó estas puertas.

| Cambia algo en | Se verifica |
| --- | --- |
| `crates/`, `Cargo.toml`, `Cargo.lock`, `proto/` | Plano de control |
| `python/`, `tests/python/`, `pyproject.toml`, `scripts/*.py` | Plano de datos |
| `scripts/`, `.github/`, `justfile` | **Los dos** |
| `docs/`, `README.md` | Ninguno: quedan SCM y documentación |

La fila de `scripts/` no es un descuido: **el instrumento que mide no se valida a sí mismo**.
Si cambia `verify.sh`, `count-tests.sh` o un guarda, la medición se repite entera con el
instrumento nuevo.

Medido: un push que sólo toca documentación y `scripts/` pasó de **~10 min a 10,1 s** cuando
se saltaron los dos planos. Un push que toca `scripts/` sigue tardando lo que tiene que
tardar (~3 min), porque ahí sí hay que remirarlo todo.

Si algún día hace falta publicar sin verificar (caso de fuerza mayor), existe
`git push --no-verify`; el `README` y este documento recomiendan no usarlo.

### Windows

Los hooks de git se ejecutan con el intérprete de shell disponible. En Windows funciona
con **Git Bash** (incluido con Git for Windows):

```powershell
& "C:\Program Files\Git\bin\bash.exe" .\scripts\install-hooks.sh
& "C:\Program Files\Git\bin\bash.exe" .\scripts\verify.sh
```

`verify.sh` añade al `PATH` tanto `~/.cargo/bin` como el `mingw64/bin` de WinLibs si los
encuentra, así que funciona lanzado desde un shell no interactivo (que es como git ejecuta
los hooks).

Si tu consola no tiene `bash`, ejecuta los mismos comandos de la tabla del apartado 3 a
mano: son exactamente los que llama `verify.sh`.

## 5. Refuerzo opcional con pre-commit

`.pre-commit-config.yaml` declara un único hook `local` que invoca `scripts/verify.sh` en
la fase `pre-push`. No descarga nada de la red ni depende de servicios externos.

```bash
pip install pre-commit
pre-commit install --hook-type pre-push
```

Es una alternativa, no un sustituto: si no tienes `pre-commit`, el hook de
`install-hooks.sh` hace lo mismo con cero dependencias.

## 6. Flujo recomendado antes de publicar

```bash
python -m ruff check --fix .     # arregla lo automático
python -m ruff format .          # formatea Python
cargo fmt --all                  # formatea Rust
./scripts/verify.sh              # verifica los dos planos
git add -A
git commit -m "feat: ..."
git push                         # el hook vuelve a verificar (red de seguridad)
```

## 7. Resolución de problemas

| Síntoma | Causa habitual | Solución |
| --- | --- | --- |
| `no se encontró un intérprete de Python` | No hay `.venv` y `python3` no está en PATH. | Crear el venv o exportar `PYTHON`. |
| `ModuleNotFoundError: ruff` | Dependencias de desarrollo no instaladas. | `pip install -e ".[dev]"`. |
| `no se encontró cargo` | Toolchain Rust ausente o fuera del `PATH`. | `winget install Rustlang.Rustup`; o `SKIP_RUST=1`. |
| `error: linker 'x86_64-w64-mingw32-gcc' not found` | Falta el linker de GNU en Windows. | `winget install BrechtSanders.WinLibs.POSIX.MSVCRT` y reiniciar el shell. |
| `error: package ID specification 'hecate-node' did not match` | El nombre del paquete usa guion bajo. | Usar `-p hecate_node` (lo hace `verify.sh`). |
| `clippy: error: unknown lint` tras actualizar Rust | Un lint nuevo se activó con `-D warnings`. | Corregir el aviso; el código generado por `tonic` ya está aislado en `mesh_proto::v1`. |
| `los stubs generados no coinciden` (paso 5) | Se editó el `.proto` sin regenerar. | `bash scripts/gen-proto.sh` y commit de los `*_pb2*.py`. |
| Tests de red fallan con `OSError: address already in use` | Puerto ocupado por otra ejecución. | Los tests usan puertos efímeros (`DEFAULT_BASE_PORT = 0`); cerrar procesos colgados. |
| `mypy: error: Library stubs not installed` | Dependencia sin tipos. | Cubierto por `ignore_missing_imports`; actualizar el paquete si persiste. |
| `VERIFICACIÓN FALLIDA` en el paso 10 | Documentación vacía o renombrada. | Completar el documento; `REQUIRED_DOCS` está en `scripts/verify.sh`. |
| El hook no se ejecuta | `core.hooksPath` apunta a otro sitio. | `git config --get core.hooksPath`; reinstalar con `HECATE_HOOKS_DIR=...`. |

## 8. Qué NO se verifica aquí

- **Rendimiento**: la latencia real depende del hardware; se mide con
  `docs/benchmarks/methodology.md`, no en `verify.sh`.
- **Seguridad de dependencias**: ejecuta `cargo audit` / `pip-audit` aparte.
- **Interoperabilidad entre máquinas**: los tests cubren el protocolo en loopback; una
  prueba entre dos equipos es manual (y recomendable antes de una release).
- **Calidad del modelo**: los fragmentos se inicializan con una semilla. La verificación
  comprueba que las matemáticas y el contrato son correctos, no que el modelo sea bueno.
