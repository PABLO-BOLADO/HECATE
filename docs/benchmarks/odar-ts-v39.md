# ODAR-TS: el ticket clave, verificado antes de codificarlo

> Ticket 3 del prompt 65, que el propio prompt llama «el más importante» y «el único que puede mover
> la tesis». Se aplica la regla 14 —`git grep` antes de escribir— y el resultado cambia el ticket.
>
> **Conclusión: ODAR ya está en el camino de la petición.** Lo que no existe es el *Thompson
> Sampling*, que es la mitad «TS» del nombre y una regla de decisión distinta.

- **Fecha:** 2026-11-02
- **Estado:** hallazgo documentado; la variante TS se especifica en §5
- **No es un paper**: no hay cita en `docs/research/` porque `ArcAsha/ODAR` no tiene identificador
  verificable (ver el informe 14, §0).

---

## 1 · Lo que el prompt pide

> **Hipótesis:** `ODARThompsonSampling` bate a `utility_matching` >10 puntos **con tokens ≤ +10 %**.
> **Acción:** 1. `git grep -l "odar" -- crates` — el agente de Prompt 64 confirmó 4 ficheros.
> Reutilizarlos. 2. Activar como `--routing-policy odar-ts` en `ingress`.

El prompt supone que ODAR existe pero **no está activo**, y que activarlo mueve la barra.

## 2 · Lo que dice `git grep`

Cuatro ficheros, y ninguno es una política llamada `ODARThompsonSampling`:

| fichero | qué contiene |
| --- | --- |
| `crates/core/mesh-router/tests/odar_ab.rs` | el A/B que **define** ODAR en este proyecto |
| `crates/core/hecate-node/tests/emergence.rs` | lo usa como una de las cuatro variantes medidas |
| `crates/core/mesh-orchestrator/src/cell_health.rs` | el comentario de «multiply ODAR `mu` by `health_score`» |
| `crates/core/mesh-router/src/dimension_posteriors.rs` | explica por qué **no** se creó `odar_estimator.rs` |

Y el A/B dice qué **es** ODAR aquí, con todas las letras
(`crates/core/mesh-router/tests/odar_ab.rs:20`):

> \* **ODAR**: media con olvido **más** desviación, orden por `mu - lambda * sigma`. Un par con la…

## 3 · Y eso es exactamente lo que hace producción

```console
$ git grep -n "calidad_ajustada_con_lambda" -- crates/core/hecate-node/src/ingress.rs
932:    self.calidad_ajustada_con_lambda(peer, LAMBDA_INCERTIDUMBRE)
```

```console
$ git grep -n "LAMBDA_INCERTIDUMBRE: f64" -- crates/core/mesh-router/src
bayesian_peer.rs:102:pub const LAMBDA_INCERTIDUMBRE: f64 = 1.0;
```

`calidad_ajustada_de` → `lower_bound(1.0)` → `mu - 1.0 * sigma`. Y `build_registry` ordena con
`calidad_ajustada_por_salud`, que llama a ésa. Cadena completa, sin huecos:

```
build_registry → calidad_ajustada_por_salud → calidad_ajustada_de
              → calidad_ajustada_con_lambda(LAMBDA_INCERTIDUMBRE = 1.0)
              → Posterior::lower_bound(1.0) = mu - sigma          ← esto es ODAR
```

**ODAR no está «sin activar». Está activo desde la `v3.6.0` y es la única ordenación que hay.** Si
el ticket 3 se ejecutara como está escrito —«activar lo que existe»— no cambiaría ni una respuesta
del binario, y ese es exactamente el defecto que la regla 8 prohíbe.

## 4 · Las otras dos piezas del nombre tampoco están donde el prompt cree

| pieza | ¿existe? | dónde |
| --- | --- | --- |
| **ODAR** (`mu − λσ`) | **sí, activo** | `bayesian_peer.rs:102`, `ingress.rs:932` |
| **Exploración** (ε-greedy con decaimiento y suelo del 1 %) | **sí** | `expert_profile.rs`, `PoliticaDeExploracion::POR_OMISION` |
| **Generador con semilla** (xorshift64\*) | **sí** | `expert_profile.rs`, `GeneradorLineal::con_semilla` |
| **Thompson Sampling** | **no** | — |

Así que «ODAR-TS» son dos cosas de las que ya existen tres cuartas partes, y la única que falta es
la que da nombre al sufijo.

## 5 · Lo que sí es un ticket: Thompson Sampling

### La diferencia, en una línea

| regla | qué hace | dónde |
| --- | --- | --- |
| ODAR (`mu − λσ`) | ordena por una **cota inferior**: pesimista, explota | activo |
| Thompson Sampling | **muestrea** de `N(mu, sigma)` y ordena por la muestra: explora solo | no existe |

TS explora por construcción: un par con `sigma` grande tiene muestras dispersas y gana el turno de
vez en cuando, sin un ε que decidir. Es la alternativa natural a ε-greedy y no es la misma política
con otro nombre: una es determinista y la otra no.

### La implementación, con las piezas que ya hay

1. `Posterior` ya expone `mu` y `sigma` (`bayesian_peer.rs:106`).
2. `GeneradorLineal` ya es un xorshift64\* con semilla declarada, y su comentario explica por qué no
   se añade `rand`: reproducibilidad.
3. Falta **una muestra gaussiana** de `N(mu, sigma)`. Box-Muller con dos uniformes del generador, sin
   dependencias nuevas.

### La hipótesis, y por qué se espera que sea negativa

> **Hipótesis:** Thompson Sampling sobre el mismo posterior bate a `mu − λσ` en ≥2 puntos de score
> en las 140 tareas, con tokens ≤ +10 %.
>
> **Criterio de falsación:** si el score no sube ≥2 puntos, la hipótesis se falsa y se publica el
> número.

Y aquí está lo que hay que decir **antes** de escribirlo, porque el repositorio ya lo sabe:

`odar_ab.rs:49` — el propio test del proyecto — dice:

> No demuestra que ODAR mejore el sistema completo. Demuestra que **con pares que cambian**, la…

y `odar_ab.rs:349`:

> Y el regret es identico al de ODAR en las mismas condiciones: no hay nada que comparar.

Con **seis células estáticas** y un perfil de cuatro constantes medidas con cinco sondas cada una,
la exploración **no tiene nada que descubrir**: no hay un par que cambie de comportamiento, así que
muestrear de una posterior bien ajustada devuelve casi siempre el mismo orden. La predicción honesta
es **+0,00 %**, igual que `utility_matching`, igual que `pareto`, igual que todo lo demás.

Eso no hace inútil el ticket: hace que su valor sea **cerrar la pregunta con una cifra** en vez de
con otra hipótesis. Si TS también da +0,00 %, la conclusión deja de ser «no hemos probado bastante
routing» y pasa a ser «el routing no es el cuello de botella, el dato lo es» — que es lo que el
ADR 0035 ya diagnosticó y lo que **RouterBench** (`2403.12031`) reporta por su cuenta.

## 6 · Corrección propuesta al ticket 3

| como lo pide el prompt | como debería ser |
| --- | --- |
| «Activar ODAR-TS en `ingress`» | «Implementar **Thompson Sampling**; ODAR ya está activo» |
| Criterio: `> utility_matching + 0,10` | Mismo criterio, pero contra **la constante y la política activa**, no contra una política que no corre en producción |
| «si funciona, celebrar y anotar como hito» | Si funciona, hito. Si no, **la cifra cierra la línea de routing** y el siguiente trabajo es el perfil de célula, no otro router |

El criterio de comparación es el cambio de fondo. `utility_matching` es una `PoliticaDeReparto` que
**no está en el camino de la petición** —el hallazgo del ticket 6 del prompt 62, con `git grep -n
"\.elige("` devolviendo cero—. Comparar contra ella una política que sí corra mediría la diferencia
entre producción y un banco, no entre dos políticas.

## 7 · Lo que este documento no afirma

- **No afirma que TS vaya a mover la barra.** Afirma que es la única pieza del nombre que falta, y
  que la predicción honesta es que no la mueva.
- **No afirma que el prompt esté equivocado al señalar el routing.** Señala bien el sitio; lo que
  falla es el diagnóstico de qué falta allí.
- **No cierra el ticket.** Lo reabre con el enunciado correcto. La implementación y la medición son
  el trabajo siguiente, y el criterio para darlo por cerrado es una cifra, no un módulo.

## 8 · Lo que se implementó, y qué mide

Thompson Sampling está en `Posterior::muestra` (`bayesian_peer.rs`), con Box–Muller sobre el
generador xorshift que ya existía. La conexión está en `ingress.rs`:

| pieza | dónde |
| --- | --- |
| muestra de `N(mu, sigma)` | `Posterior::muestra(&mut GeneradorLineal)` |
| muestreo desde el estado | `PeerReliability::calidad_muestreada_de(peer)` |
| selección de política | `PoliticaDeOrden::{Odar, Thompson}` y `--routing-policy` |
| punto de decisión | `IngressState::calidad_para_el_registro` |
| publicación | `/v1/metrics` → `routing_policy` |

```console
$ hecate-node serve ... --mock-backend --routing-policy thompson
$ curl -s http://127.0.0.1:18100/v1/metrics | jq .routing_policy
"thompson"
```

### Medido, con cuatro tests que se pueden leer

| test | qué fija |
| --- | --- |
| `la_muestra_cae_dentro_de_tres_sigmas_casi_siempre` | 2000 muestras, >1980 dentro de `mu ± 3σ`: Box–Muller está bien |
| `la_media_de_las_muestras_se_acerca_a_mu` | 5000 muestras, media a menos de `σ/10` de `mu`: sin sesgo |
| `con_sigma_cero_la_muestra_es_la_media` | sin dispersión no se inventa variación |
| `thompson_explora_donde_odar_no` | con dos pares de **igual media** (σ 0,01 y 0,20), ODAR elige siempre al seguro y Thompson al incierto **más de 50 veces de 1000** |

El cuarto es el que justifica la política entera: es la diferencia medida, no afirmada.

Y en el camino de la petición:

| test | qué fija |
| --- | --- |
| `con_odar_la_calidad_del_registro_es_determinista` | dos llamadas seguidas dan el mismo número (`f64::EPSILON`) |
| `con_thompson_la_calidad_del_registro_varia_entre_llamadas` | >15 de 19 pares consecutivos difieren: está muestreando |
| `thompson_no_inventa_calidad_donde_no_la_hay` | sin observaciones devuelve `None`, igual que ODAR |
| `la_politica_de_orden_por_omision_es_la_de_siempre` | `Default = Odar`: un parche no cambia el orden de todos los nodos |

### Lo que sigue sin medirse, y es lo único que importa

**El delta de score en las 140 tareas.** No se ha medido, y no por falta de ganas: exige alimentar
`registrar_calidad_con_prompt` con pares reales a lo largo de una tanda, que es el arnés de
`metrica_21`/`metrica_23`, y ese arnés no tiene hoy un enjambre con calidad variable por par.

La predicción escrita en §5 sigue en pie: **+0,00 %**. Si se mide y sale eso, la conclusión no es
«Thompson no sirve»: es que **el routing por perfil no bate a la constante con seis células
estáticas**, que es lo que RouterBench (`2403.12031`) reporta sobre su propio banco. Eso cierra la
línea de trabajo en vez de dejarla abierta, y ese es el valor real del ticket.
