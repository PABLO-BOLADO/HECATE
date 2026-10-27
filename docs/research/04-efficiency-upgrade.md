# 04 · Vías de upgrade de eficiencia

> **Pregunta que responde este documento:** ¿qué upgrade de eficiencia es **sustancial y medible**
> con el hardware actual? Sin elegir una sola vía: **ordenarlas por relación ganancia/coste** y
> marcar cuál se implementa primero.
>
> **Hardware real disponible `[REPO]`:** un equipo (Intel Core Ultra 7 255H, 16 hilos, 64 GB
> DDR5-5600, RTX PRO 500 Laptop 6,4 GB, Windows 11). 34–37 GFLOPS fp32, 12–20 GB/s de ancho de
> banda, 1210 MB/s de disco (`docs/benchmarks/hardware-real.md:35-54`). **Un** nodo medido de
> cuatro; los otros tres siguen declarados (`docs/portability.md:31-38`).

---

## 1. Las cuatro vías

| Vía | Evidencia disponible | Aplicabilidad real a HECATE `[REPO]` | Coste | Riesgo |
| --- | --- | --- | --- | --- |
| **V1. Híbridos MoE-SSM** (Mamba2, Nemotron 3, Kimi Linear KDA) | Escalado O(n) o casi-lineal frente a O(n²); taxonomía 2026 con 13 familias `[BRIEFING]` | **Nula hoy.** Exigiría un modelo híbrido como base **y** un backend que lo soporte. Los backends existen en `mesh-worker-net/src/backend/` pero **ninguno se ha hablado** salvo `llama.cpp` | **Alto** (backend nuevo + modelo nuevo) | Alto: se cambia la base del proyecto |
| **V2. NCM coarse-to-fine** | 10–31× más rápido que difusión, 4–5× menos tokens `[BRIEFING]` | **Ya está en el nombre del proyecto, pero no en el código.** Ver `01-ncm-vs-diffusion-vs-tokenization.md` §2: no hay niveles, ni cabeza de códigos, ni generación | **Medio** (auditoría + reimplementación parcial) | Alto reputacional si se sigue publicando NCM sin implementarlo |
| **V3. Speculative decoding descentralizado** | 2,56–2,59× en HumanEval/GSM8K `[BRIEFING]`; y **el esqueleto ya existe** | **Media-alta.** `speculative.rs` implementa muestreo por rechazo correcto (`mesh-orchestrator/src/speculative.rs:114-182`) pero es una **simulación**: RNG sembrado, único llamador `main.rs:597-650`, sin modelo cargado | **Bajo** (el esqueleto está) | Medio: el esqueleto es de simulación; conectarlo a motores reales es trabajo nuevo |
| **V4. KV cache comprimida** | CacheGen 3,5–4,3× `[BRIEFING]`; **el repo ya mide 3,556× y 4,741×** | **Alta.** `kv_cache.rs:83-139` es un cuantizador real con error medido; `kv/cachegen.py:135-241` empaqueta con ancho de bits adaptativo. **Pero no está en ningún pipeline multi-nodo** | **Bajo** | Bajo: ya está medido; falta integrarlo |

### 1.1 Por qué V1 va la última

No por falta de mérito técnico, sino porque **exige cambiar tres cosas a la vez**: el modelo base,
el backend y el modelo de coste. Con un solo nodo medido y sin vLLM ni MLC instalados
(`docs/benchmarks/final.md:65`), una vía que empieza por «adopta un modelo híbrido» no es
ejecutable este trimestre. **Condición de reapertura:** un nodo real con un modelo híbrido servido
por un backend que ya funcione (`llama.cpp` soporta algunos SSM; comprobarlo antes de decidir).

### 1.2 Por qué V2 no es «la vía obvia» aunque dé nombre al proyecto

La tentación es decir «implementamos NCM y ganamos 10–31×». Eso **violaría la regla de honestidad**
por tres motivos:

1. Los 10–31× son frente a **difusión**, no frente a lo que HECATE hace hoy. Comparar contra lo que
   no se ejecuta no es una mejora.
2. Requiere C1–C6 del documento 01, que es un trabajo de **investigación aplicada**, no de
   integración. Puede no converger.
3. El estado actual no está roto: el plano de control funciona. V2 mejora el **modelo**, no el
   **sistema**.

**Reformulación honesta de V2:** no es «ganar 10–31×», es **dejar de afirmar algo que no se
cumple**. El entregable de V2 es una decisión binaria y documentada:

- (a) **Se implementa NCM de verdad** (fases C1–C6), o
- (b) **Se renombra lo que hay** y `docs/ncm.md` deja de describir una arquitectura inexistente.

Cualquiera de las dos cierra el hueco. La tercera opción —seguir como estamos— es la única que no.

### 1.3 Por qué V3 es la más prometedora a corto plazo

Porque el **80 % del trabajo difícil ya está hecho y verificado**:

| Pieza | Estado `[REPO]` |
| --- | --- |
| Muestreo por rechazo $\min(1, p/q)$ | **Correcto**, `speculative.rs:114-119` |
| Aceptación esperada $\sum \min(p_i,q_i)$ | **Correcta**, `:171-173` |
| Barrido de divergencia con desviación frente a la teoría ≤ 0,009 | **Medido**, `docs/benchmarks/backend-federation.md:53` |
| Simulación reproducible por semilla | **Sí**, `:44-49` |
| Integración con el router | **No.** Único llamador `main.rs:597-650` |
| Integración con un motor real | **No.** Requiere dos modelos cargados y el repo declara no tenerlos (`main.rs:596`) |

Falta exactamente una cosa: **convertir el draft model en un experto del router** y servir la
pareja draft/target por el mismo camino que el resto. Eso engancha con
`06-architecture-proposal.md` §3.2: si el draft es un experto más, el router no necesita saber que
existe speculative decoding.

### 1.4 Por qué V4 se puede cerrar casi sola

El cuantizador es real y **el error está medido**:

- `mesh-worker-net/src/kv_cache.rs:83-167`: i8 por bloques de 32 valores + escala `f32`.
- Compresión medida: **3,56×** (128 B → 36 B), `docs/benchmarks/moe-sharding.md:53-55`.
- Python: **3,556×** y **4,741×** con 9,00 y 6,75 bits por valor, error relativo 0,0011 y 0,0021
  (`docs/benchmarks/transport.md:43-44`).
- Hubo un bug histórico de signo por truncación de bits (error 0,87 en vez de 0,001) que **se
  encontró y se corrigió** (`transport.md:56`). Eso es un dato de calidad del código.

Lo que falta **no** es el códec: es **el pipeline**. Hoy no hay ningún flujo multi-nodo que envíe
KV entre nodos, porque **no existe almacén de KV** (`00-repo-inventory.md` §0.5.3). Es decir: V4
está al revés de como se suele contar — el códec está listo y el caso de uso no existe.

> **Esto obliga a reordenar.** «Integrar KV comprimida en el pipeline multi-nodo» suena a trabajo
> de integración; en realidad **primero hay que crear el pipeline** (KV cache real entre prefill y
> decode), que es un prerrequisito de Narwhal/desagregación, no de compresión.

---

## 2. Tabla de decisión ordenada por ganancia / coste

| Orden | Vía | Ganancia esperada | ¿Medida hoy? | Coste | Riesgo | Condición de reapertura |
| --- | --- | --- | --- | --- | --- | --- |
| **1** | **V3 · Speculative como experto del router** | 1,3–2,5× de latencia p50 en tareas repetitivas (`[BRIEFING]`); con el esqueleto ya validado | Simulación sí; **real no** | **Bajo** | Medio (conectar a motores reales) | Se revisa si el hit rate medido baja de 0,5 con un draft real |
| **2** | **V4a · Crear el KV cache de ejecución** (prerrequisito) | Habilita desagregación prefill/decode y reutilización entre turnos | No | Medio | Medio (hay que definir propiedad y desalojo) | Si no aparece un caso de uso multi-turno medido, no se hace |
| **3** | **V4b · KV comprimida sobre ese cache** | 3,5–4,7× de tráfico KV (códec ya medido) | **Sí, el códec** | **Bajo** (una vez existe V4a) | Bajo | Se revisa si el error de reconstrucción degrada la calidad de generación (hoy `NO`, `final.md:67`) |
| **4** | **V2 · NCM coarse-to-fine** | Dejar de publicar algo falso; ganancia real **desconocida** | No | Medio-alto | Alto reputacional | Se revisa si el usuario decide renombrar en lugar de implementar |
| **5** | **V1 · Híbridos MoE-SSM** | O(n) frente a O(n²) `[BRIEFING]` | No | Alto | Alto | Se revisa cuando haya un nodo real sirviendo un modelo híbrido |

### 2.1 Qué se implementa primero, y por qué

**V3 primero.** Tres razones que se pueden defender con el repositorio en la mano:

1. **Es la única con esqueleto validado y medición de corrección** (desviación ≤ 0,009,
   `backend-federation.md:53`).
2. **No exige hardware nuevo.** Dos modelos pequeños en el mismo equipo bastan; el repo ya tiene
   `mock` y `llama.cpp` para el camino.
3. **Engancha con la fase B** (`ExpertRegistry` / `ExpertRouter`): el draft es un experto más, así
   que V3 y B se implementan juntas y se validan con el mismo test.

**V4b no se implementa antes de V4a.** Aunque el códec está listo, comprimir un KV que no existe no
es una mejora, es una metáfora.

---

## 3. Lo que **no** se propone, y por qué

| Idea tentadora | Por qué no |
| --- | --- |
| Subir de `int4` a ternario para ganar huella | `docs/portability.md:125-135` ya documenta que las huellas declaradas estaban mal: `int4` declaraba 1,75 GB y la real es 2,19 GB (+25 %), ternario +50 %. Cambiar de cuantización sin arreglar el modelo de huella multiplica el error |
| Repartir por operador dentro de un nodo | **Resultado negativo ya medido**: «la más barata es **la uniforme**» en todos los perfiles realistas (`docs/hardware-agnosticism.md:37`), y `final.md:69` lo registra como negativo. No se reabre sin un perfil donde el reparto gane |
| Optimizar el camino caliente del plano de control | **Resultado negativo ya medido**: +0,07 %, «indistinguible del ruido» (`docs/performance/hot-paths.md:206`). Los cambios se conservaron «por corrección estructural, no por rendimiento» (`:208-214`) |
| Garantizar un factor de latencia | **Promesa retirada en `v1.3.0`** (`docs/benchmarks/host-guarantee.md:3-5, :16, :267-268`). No se puede certificar un máximo porque la dispersión es del orden del efecto |
| Instalar free-threading | **ADR 0010** lo cierra con condición de reapertura explícita (`0010:47-50`): no hay `torch` para `3.14t`. El bench emite `nan` en lugar de un 1,0× falso (`docs/benchmarks/free-threading.md:35-36`) |
| Añadir TensorRT-LLM | **ADR 0011** lo cierra: requiere un nodo con ≥ 24 GB de VRAM que no existe (`0011:37-39`) |

Este bloque es tan importante como la tabla de arriba: **seis de las siete vías «obvias» ya se
midieron y perdieron.** El valor del documento no es proponer más, sino no repetir.

---

## 4. Cómo se mediría cada ganancia (sin inventar una sola cifra)

Regla heredada del repositorio: **ninguna garantía se publica sin distribución**. El `2,31×` se
retiró porque oscilaba entre 1,24× y 2,31× (`host-guarantee.md:243-245, :267-268`). Por tanto:

| Vía | Diseño de medición exigido antes de publicar nada |
| --- | --- |
| V3 | **Pares intercalados** de la misma carga con y sin speculative, al menos 6 pares, alternando el orden, reportando **mediana y rango**, no una pasada. Carga con salt por ejecución para invalidar el prefix caching del motor (lección de `backend-federation-real.md:63-65`) |
| V4a | Medir **aciertos de caché** (turnos que reutilizan KV) y **bytes movidos** entre nodos. Sin dos máquinas, solo se puede medir bytes en loopback, y hay que decirlo |
| V4b | Reportar **ratio de compresión y error de reconstrucción**, y además **calidad de generación** sobre un LM cargado. Hoy esa última es `NO` (`final.md:67`) y sin ella V4b no se puede aprobar |
| V2 | Solo se puede medir después de C1–C6. Antes, la métrica es **documental**: ¿`docs/ncm.md` describe lo que el código hace? |
| V1 | Exige el nodo híbrido. Antes de eso no hay nada que medir |

---

## 5. Criterio de salida de este documento

- [x] Cuatro vías evaluadas con evidencia y aplicabilidad, no con entusiasmo.
- [x] Tabla de decisión **ordenada** por ganancia/coste, con condición de reapertura por fila.
- [x] Se marca **cuál se implementa primero** (V3) y **por qué**.
- [x] Se identifica un **prerrequisito invertido**: V4b depende de V4a, y V4a no existe.
- [x] Se listan las seis vías ya medidas y perdidas, para no repetirlas.
- [x] Cada ganancia tiene un **diseño de medición** explícito; ninguna cifra nueva se afirma.
