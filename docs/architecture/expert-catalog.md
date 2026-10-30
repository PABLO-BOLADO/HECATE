# El catálogo de expertos: qué es un experto en HECATE y por qué no hace falta IntBMoE

> Tickets 10 y 11 del prompt 46. Implementación: `crates/core/mesh-router/src/expert_catalog.rs`.
>
> **Este documento decide y el código ya lo implementa**, en ese orden: el ticket 10 pedía escribir
> la decisión antes de implementar y así se hizo.

## 1. Qué es un experto en HECATE

Un par `(model_id, skill)` con una ubicación de pesos y un coste de memoria:

| Campo | Qué es |
| --- | --- |
| `experto_id` | Identificador único en el catálogo (`mate@nodo-a`) |
| `model_id` | El modelo tal y como lo entiende el backend (`ncm-math`) |
| `skill` | La habilidad que declara, si declara alguna |
| `pesos` | `Local{ruta}` o `Mesh{model_id}` |
| `bytes_residentes` | Lo que ocupa al cargarse |
| `latencia_base_ms` | Latencia declarada, no medida |

**Un experto es un modelo completo**, no un fragmento de uno mayor. Esto no es una simplificación
deliberada: es lo que el sistema ya hace. `InferenceBackend` habla HTTP con llama.cpp y sirve
nombres de modelo fijos; no existe forma de pedir «la mitad de los pesos de A más un cuarto de B».

## 2. La decisión: catálogo de modelos completos, sin IntBMoE

**No se implementa IntBMoE** (codebook de pesos + hypernetwork que compone el experto en tiempo de
ejecución). La razón es una cuenta, no una opinión:

| Requisito de IntBMoE | Estado en HECATE |
| --- | --- |
| Presupuesto de 60 ms por petición (AMap, producción) | Entrenar **41 216** parámetros en esta máquina cuesta **18 s por época**. Una pasada de hypernetwork es más barata que una época, pero el orden de magnitud está tres órdenes por encima de 60 ms en CPU |
| Codebook de fragmentos de pesos compartido | No existe. Cada experto es un `.gguf` opaco del que no se pueden extraer fragmentos |
| Hypernetwork entrenada | No existe, y entrenarla exige el corpus que el prompt 45 ya demostró insuficiente |
| Vocabulario y dimensión compartidos entre expertos | Cada modelo trae el suyo |

Añadir IntBMoE sería construir tres piezas nuevas —codebook, hypernetwork y un cargador de pesos
parciales— para un presupuesto que esta máquina no cumple, encima de un corpus que ya se midió como
insuficiente. **El catálogo simple resuelve el problema real** («¿qué modelo sirve esta skill y
dónde está?») sin ninguna de esas tres piezas.

### Cuándo se reabre esta decisión

1. **Si el corpus deja de ser el cuello de botella** (100× más texto), porque entonces una
   hypernetwork tendría algo que aprender.
2. **Si aparece acelerador** donde una pasada de hypernetwork baje de 60 ms. Hoy es CPU.
3. **Si aparece un formato de pesos inspeccionable** que permita extraer fragmentos de un `.gguf`.
   Hoy el backend los trata como opacos.

## 3. Qué hace el catálogo

```rust
let mut catalogo = ExpertCatalog::new();
catalogo.register(Experto::local("mate@a", "ncm-math", "models/math.gguf").with_skill("math"))?;
let elegido = catalogo.resolve("math");      // primer especialista, por identificador
let handles = catalogo.handles();            // lo que el router ya sabe ordenar
```

Decisiones que conviene explicar porque no son obvias:

### El orden es por identificador, no por inserción

Dos catálogos con las mismas entradas dan la misma respuesta aunque se hayan cargado en distinto
orden. Sin eso, el resultado dependería del orden de un fichero de configuración y un test que
pasara podría fallar al reordenar el JSON. Hay un test que lo comprueba cargando en orden inverso.

### Un identificador repetido es un error, no una sobrescritura

Dos entradas con el mismo identificador y distinta ruta son un error de configuración que en
producción se descubriría en la primera petición, cuando el nodo intentara cargar un fichero que no
existe. Fallar al registrar lo convierte en un error de arranque.

### Un generalista no responde a una skill que no declara

`resolve("math")` devuelve expertos que **declaran** `math`. Un experto sin skill es un respaldo
legítimo para el router, pero no es el especialista de nada. Es el mismo defecto que ya se corrigió
en el prompt anterior con `declares_skill`: admitir a un generalista para cualquier consulta no es
preferirlo, y el desempate acababa decidiéndolo el orden alfabético.

### Los `handles()` salen sin calidad

Traducir el catálogo a `ExpertHandle` deja `quality` en `None` a propósito. Si se rellenara con un
valor neutro, un experto **recién registrado** competiría como si estuviera medido. La calidad la
pone el ingress con lo observado (ahora con ODAR). Hay un test que lo fija.

## 4. La premisa falsa del encargo: el fichero no puede ir donde se pedía

El ticket pedía `crates/core/mesh-scheduler/src/expert_catalog.rs`. **No puede ser**, y la prueba
está en los manifiestos:

```text
mesh-router  ->  mesh_scheduler      (crates/core/mesh-router/Cargo.toml)
mesh-scheduler  ->  mesh_profiler
```

`ExpertHandle` y `SkillTag` viven en `mesh-router`. Poner el catálogo en `mesh-scheduler` obligaría
a que el planificador dependiera del router para conocer los tipos que indexa, y eso es una
dependencia circular que cargo rechaza. El catálogo vive junto a los tipos que indexa.

## 5. Lo que NO se ha hecho, y por qué

- **Sustituir `NodeRegistry` por el catálogo en el camino de la petición.** El ticket 11 lo pedía.
  El catálogo existe, está probado y produce los `ExpertHandle` que el router consume, pero el
  ingress sigue construyendo su registro desde el descubrimiento y los flags.
  Hacerlo bien exige decidir qué pasa cuando el catálogo y el gossip **discrepan** —un experto
  registrado que no está en ningún nodo, o un nodo que sirve un modelo que no está en el
  catálogo—, y esa política no está en este ticket. Sustituirlo sin esa decisión cambiaría un
  comportamiento verificado por otro sin especificar.
- **Cargar el catálogo desde `model-zoo.json`.** El formato es compatible (`from_json` acepta una
  lista), pero `model-zoo.json` describe variantes de cuantización, no expertos con skill, y
  fusionar los dos esquemas ahora sería inventar un formato antes de tener el caso de uso.

## 6. Dónde se conecta cuando se conecte

El punto de unión ya está: `ExpertCatalog::handles()` devuelve exactamente lo que
`LocalFirstExpertRouter` ordena. Lo que falta es que el ingress construya su `ExpertRegistry` a
partir de `handles()` **más** el descubrimiento, con la política de discrepancia escrita. Es una
decisión de producto, no de código.
