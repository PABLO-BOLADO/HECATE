# Baseline de la ronda 94 · «la ronda que cablea», sellado antes de medir

> **Ronda 94** · base `v4.3.11` (`9b4b69d`) · capacidad **69,07** · objetivo R38 **70,92**.
> **R12** (hipótesis falsable antes de codificar) y **R72** (el sello va antes de medir).
> Este documento se escribe **antes de la primera generación**; cambiarlo después invalida las
> predicciones, no las mejora.

## 1 · Las cinco comprobaciones de T1, y su resultado

| qué | el prompt dice | el árbol dice | ¿cuadra? |
| --- | ---: | ---: | :---: |
| `git status --porcelain` | vacío | **vacío** | sí |
| `version` en `Cargo.toml` | 4.3.11 | **4.3.11** | sí |
| `verify_steps` | 137 | **137** | sí |
| `rust_tests` | 1420 | **1420** | sí |
| `python_tests` | 927 | **927** | sí |
| `adr_count` / `docs_count` | 194 / 846 | **194 / 846** | sí |
| `**CAPACIDAD:**` | 69.07 | **69.07** | sí |
| `docs/adr/0203-release-decision.md` | existe | **existe** | sí |

**Las ocho cuadran.** La ronda arranca sobre la base que el prompt describe.

## 2 · La salida de §11, pegada tal cual

```text
===== 0 · el arbol =====
--- git status --porcelain
--- version
version = "4.3.11"
--- metrics.json
{'version': '4.3.11', 'verify_steps': 137, 'verify_steps_without_rust': 132, 'rust_tests': 1420, 'python_tests': 927, 'adr_count': 194, 'docs_count': 846, 'next_version': '4.4.0'}

===== 1 · H3 · las dos cifras del documento canonico =====
1:# Capacidad demostrada: 68,23 % — los cuatro ejes, medidos sobre bancos ciegos, y **las bajadas se publican**
15:**CAPACIDAD: 69.07**
17:> **La ronda 93 SUBE la cifra 0,84 puntos, de 68,23 a 69,07, y no por una mejora del sistema: por una
33:> **La ronda 92 SUBIÓ la cifra 4,77 puntos, de 63,46 a 68,23, y aun así NO cumplió R38** (la base es

===== 2 · H4 · la divergencia de refs =====
--- origin/main..main
--- main..origin/main
--- rev-parse
9b4b69d7fcf906bb262bbe89372d210cc953deb7
9b4b69d7fcf906bb262bbe89372d210cc953deb7

===== 3 · H1 · que artefacto lee la formula =====
--- grep calidad-banco-v9
85:#   * `examples/calidad-banco-v92-analisis.json` publica `throughput_tareas_por_s = 0,5534`, que son
897:    generacion. `examples/calidad-banco-v92-analisis.json` trae las 140 tareas del banco canonico
918:    ruta = EJEMPLOS / "calidad-banco-v92-analisis.json"
934:    origen = "examples/calidad-banco-v92-analisis.json -> 140 tareas del banco canonico"
--- grep medida_v92_del_producto
889:def medida_v92_del_producto() -> dict[str, tuple[float, str]]:
1224:    estados.update(medida_v92_del_producto())
--- ls artefactos
-rw-r--r-- 1 PABLO_BOLADO 197609 5509 Nov 12 14:54 examples/calidad-banco-v92-analisis.json
-rw-r--r-- 1 PABLO_BOLADO 197609 2808 Nov 13 09:40 examples/calidad-banco-v93-analisis.json

===== 6 · el ultimo ADR y la ultima regla =====
--- ADRs
docs/adr/0200-meta-units.md
docs/adr/0201-truncated-arm.md
docs/adr/0202-budget-priority.md
docs/adr/0203-release-decision.md
--- reglas
R158
R0911
R0912

===== 7 · el ledger =====
RONDA 93 � RONDA COMPLETA � 84/84 tickets
base v4.3.10 (8d2e898) � commits 10/10
siguiente comando: python scripts/check-constancia.py

===== 4 � H2 � la funcion que no usa sus argumentos =====
  T(0.5534; 28.60) = 17.2919
  T(0.9;    40.0)  = 17.2919
  iguales? True  ->  H2 CONFIRMADO

===== 5 � la capacidad vigente, con procedencia por item =====
  CAPACIDAD = 69.07
  calidad_del_banco                     0.5049  <-  examples/calidad-banco-v92-analisis.json -> 140 tareas del banco canonico, not
  tareas_compuestas_resueltas         0.028689  <-  examples/collective-intelligence-v78-p1.json -> tejido_resuelve / tareas = 7/6
  tests_en_verde                           1.0  <-  bash scripts/verify.sh (si falla, el paso 26 ni se ejecuta)
  supervivencia_al_fallo              0.833333  <-  examples/route-d-failover.json -> peticiones_perdidas / tareas
  estabilidad_de_la_politica           0.90375  <-  examples/stability-v41.json -> desviacion
  interfaces_de_primera                    1.0  <-  crates/core/mesh-worker-net/src/ -> interfaces con modulo propio
  nodos_fisicos                       0.333333  <-  docs/operations/jetson-formateado.md + laptop-formateado.md (uname -a real)
  tokens_por_tarea                    0.524476  <-  examples/calidad-banco-v92-analisis.json -> 140 tareas del banco canonico, 28.
  latencia_p50                             1.0  <-  examples/calidad-banco-v92-analisis.json -> 140 tareas del banco canonico, p50
  falsaciones_con_artefacto                1.0  <-  scripts/audit-tickets.py -> falsado
  cero_huerfanos                           1.0  <-  scripts/audit-tickets.py -> huerfano
  ttft_p50                            0.928587  <-  examples/api-latency.json -> numeros.ttft_ms (226 ms)
  e2e_100                                  1.0  <-  examples/api-latency.json -> numeros.e2e_100_ms (10439 ms)
  e2e_500                                  1.0  <-  examples/api-latency.json -> numeros.e2e_500_ms (53215 ms)
  overhead_hecate                          1.0  <-  examples/api-latency.json -> numeros.overhead_hecate_ms (36 ms)
  streaming_first                     0.884369  <-  examples/api-latency.json -> numeros.streaming_first_ms (226 ms)
  throughput                          0.432297  <-  examples/calidad-banco-v92-analisis.json -> 140 tareas del banco canonico, 17.
  acierto_del_banco                       0.35  <-  examples/calidad-banco-v92-analisis.json -> 140 tareas del banco canonico, aci
  calibracion                           0.6701  <-  examples/intelligence-scaling.json -> N=3 (qwen2.5-3b-q4_k_m+qwen2.5-0.5b-q4_k
  cobertura_de_categorias               0.8571  <-  examples/calidad-banco-v92-analisis.json -> 140 tareas del banco canonico, 6 d
  robustez_en_dificil                   0.5255  <-  examples/intelligence-scaling.json -> N=3 (qwen2.5-3b-q4_k_m+qwen2.5-0.5b-q4_k
  capacidad_solo_tejido                  0.375  <-  examples/eje-capacidad-v87.json -> banco examples/ciego-1-v82.json (sellado)
  cobertura_coste                          0.0  <-  examples/eje-cobertura-v91.json -> RETIRADO por su control: desenlace 'efecto 
  coherencia                               0.0  <-  examples/eje-coherencia-v87.json -> RETIRADO por su control: desenlace 'efecto
  versatilidad                             0.0  <-  examples/eje-versatilidad-v87.json -> banco examples/ciego-1-v82.json (sellado

```

## 3 · Los cinco hallazgos, con su veredicto **medido**

| # | hallazgo | veredicto | medición |
| --- | --- | :---: | --- |
| **H1** | la fórmula cobra el contrato de la ronda 92 mientras el producto ejecuta el de la 93 | **CONFIRMADO** | **seis** ítems leen `calidad-banco-v92-analisis.json` (L918): `calidad_del_banco` 0,5049 · `acierto_del_banco` 0,35 · `cobertura_de_categorias` 0,8571 · `tokens_por_tarea` 0,524476 · `latencia_p50` 1,0 · `throughput` 0,432297. El `v93` existe y **no se abre** |
| **H2** | una función cuyos argumentos no cambian su salida | **CONFIRMADO** | `T(0,5534; 28,60) = 17.2919` y `T(0,9; 40,0) = 17.2919`: **el mismo número** |
| **H3** | el documento canónico publica dos capacidades | **CONFIRMADO** | `real-progress.md` L1 = **68,23** · L15 = **69.07** |
| **H4** | la base de la ronda no está en origin | **FALSADO** | `origin/main..main` y `main..origin/main` **vacíos**; `main == origin/main == 9b4b69d`. El ref estaba obsoleto porque el push de la fase 9 de la ronda 93 **seguía en vuelo** cuando se leyó; terminó en `[137/137]` y el tag `v4.3.11` se publicó después |
| **H5** | la condición del ítem nombrado es imposible | **pendiente** | se decide en la fase 8, con la rampa ya medida en la ronda 93 |

**H4 se retira con su medición, no con una opinión** (R14). Y no se retira el riesgo: la puerta de
la ronda 93 **sí** corrió sobre el commit, pero el acta se escribió antes de que el push terminara.
Eso es un defecto de secuencia, y queda anotado en T9.

## 4 · El banco de 140 tareas, sellado (T23, adelantado a propósito)

**R72 exige el sello antes de la primera generación, y el sello es de la fase 4.** Se publica aquí
porque escribirlo en la fase 4 lo pondría *después* de haber empezado a medir en la fase 4. Un sello
que se escribe al final de la fase que sella no sella nada.

| qué | valor |
| --- | --- |
| fichero | `examples/judge-tasks.json` |
| tareas | **140** |
| categorías | **7**: `codigo`, `conocimiento`, `creatividad`, `depuracion`, `matematicas`, `razonamiento`, `uso_herramientas` |
| sha256 (compacto, `separators=(",",":")`, claves ordenadas) | `6146a9c9e301e3d66deafaebe98830ed187f71ea714d9e3c25549a3f1d85528a` |

**El sello es recalculable**, que es lo que la ronda 87 aprendió a costa del banco de creatividad:

```bash
.venv/Scripts/python.exe -c "import hashlib,json;b=json.load(open('examples/judge-tasks.json'));
print(hashlib.sha256(json.dumps(b,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest())"
```

## 5 · Las siete predicciones, escritas antes de medir

| # | predicción | criterio de falsación | dónde se contrasta |
| ---: | --- | --- | --- |
| **P1** | la nota de las 140 tareas canónicas con el contrato v93 es **≥ 0,62** | < 0,55 → el 0,6758 de n=35 era un artefacto del subconjunto | `examples/calidad-banco-v94-analisis.json` → `con_instruccion.nota` |
| **P2** | `cobertura_de_categorias` con el contrato v93 sobre 140 tareas sigue en **≥ 6 de 7** (≥ 0,8571) | < 6 de 7 → el contrato cuesta una categoría y el recableado **baja** la cifra | `examples/calidad-banco-v94-analisis.json` → `por_categoria` |
| **P3** | el recableado mueve la capacidad entre **+1,00 y +2,20** | fuera de la banda → la aritmética de §0 estaba mal y se publica el error | `compute-capacity.py --json` antes y después |
| **P4** | la capacidad cierra **< 70,92** y **no** se emite `v4.4.0` | ≥ 70,92 → sí hay minor, y R38 se cumple | `compute-capacity.py --json` |
| **P5** | `T(0,5534; 28,60)` y `T(0,9; 40,0)` devuelven **el mismo** número antes del arreglo | si difieren, H2 es falso y el hallazgo se retira con su medición | `.venv/Scripts/python.exe /c/tmp/p94-h2.py` |
| **P6** | `codigo` con un formato que permita razonar sube su nota **≥ +0,07** (0,6273 → ≥ 0,6973) | < +0,03 → el formato corto no es el cuello de `codigo` y se cierra como `falsado` | `examples/formato-por-categoria-v94.json` |
| **P7** | el traspaso queda en **0 de 0** abiertos, con el ledger en verde | cualquier abierto sin dueño → R26 | `estado-ronda.py` + `check-constancia.py` |

## 6 · El presupuesto declarado (R124, R157) · 438 de 500

| fase · ticket | qué | generaciones | prioridad |
| --- | --- | ---: | ---: |
| 4 · T25 | 140 tareas × `con_instruccion` con el contrato v94 | **140** | 1 |
| 4 · T29 | 140 tareas × `sin_instruccion` (contraste) | **140** | 3 |
| 7 · T57 | `codigo` × `razonado_breve` | **20** | 2 |
| 7 · T58 | `matematicas` × `razonado_breve` | **20** | 2 |
| 7 · T59 | `conocimiento` + `creatividad` × `razonado_breve` | **20** | 3 |
| 8 · T67 | comparador nuevo sobre volcados existentes | **0** | 1 |
| 8 · T72 | resolución del eje (aritmética) | **0** | 1 |
| — | margen para repeticiones y fallos de red | **98** | — |
| **total** | | **438** | techo 500 |

**No se abre la ronda con más de 500 pendientes:** se abren **438**, con **62** de margen sobre el
techo y **98** declarados para repeticiones.

## 7 · Los dos desacuerdos del prompt con el árbol, y por qué no paran la ronda

La cabecera del prompt manda parar si una cifra **del árbol** no cuadra. Las ocho de T1 cuadran. Lo
que no cuadra son dos cifras **internas del prompt**, y se documentan aquí en vez de en un
`desacuerdo-p94.md` porque el árbol no las contradice: las contradice el propio prompt.

| qué dice el prompt | qué es cierto | resolución |
| --- | --- | --- |
| «84 tickets repartidos en **9 fases**» y `--fases 9` | las fases enumeradas son **0 a 9: diez**, y el calendario del §9 tiene **diez filas** | se usa **10**. La suma de los rangos da **84** exactos, que es lo que importa |
| `estado-ronda.py --iniciar 94 --fases 9 --tickets 84` y `--hecho T17` | ese script es **de solo lectura** y **no acepta argumentos**; su docstring lo dice: «No escribe. No cierra fases. No decide» | el libro se crea con un generador y se mueve con `cierra-fase-v94.py`, igual que en la ronda 93 |

**«158 reglas» tampoco es un recuento.** Son **70** las que la puerta ejecuta, **111** los
identificadores citados y **158** el techo de numeración. Está desarrollado en
[`reglas-p94.md`](reglas-p94.md), que es el artefacto de T3.

## 8 · El sello de este documento

**Se calcula sobre todo lo anterior, sin esta sección.** Así es recalculable: un sello que se
calcula sobre sí mismo no se puede comprobar nunca, y entonces no sella (lección de la ronda 87).

- `sha256` de este fichero **sin esta sección**: `17c5e178ce7753199ebe8bca11332eb90b9604f6ec3062034a221fd8392f4872`

```bash
# recalcular: todo menos las lineas desde '## 8 · El sello'
sed '/^## 8 · El sello/,$d' docs/operations/prompt94-baseline.md | sha256sum
```

