# ADR 0016 · Skill-MoE: reclutar `k` especialistas y preferir al que declara la skill

- **Estado:** aceptado, con una parte **rechazada** y documentada
- **Fecha:** 2026-10-29
- **Fase:** 10 del roadmap (`v2.2.0`)
- **Relacionado:** [ADR 0004](0004-backend-federation.md) (federación de motores), [ADR 0003](0003-halda-scheduling.md) (planificación)

## Contexto

El enrutado por especialidad existía desde la `v1.9.0`: el prompt se clasifica, la skill viaja en
la `Query` y el router filtra. Tenía dos huecos que sólo se ven al intentar sacarle partido:

1. **Un especialista no ganaba a un generalista.** `matches` admite a un experto sin skill
   declarada para cualquier consulta —correcto, es un respaldo—, pero el orden entre candidatos lo
   decidía la latencia y, en empate, el **identificador alfabético**. Con dos pares a la misma
   latencia, `general@ncm-general` ordena antes que `matematicas@ncm-math`, así que el especialista
   **nunca** se elegía. Declarar una especialidad no servía para ser preferido.
2. **Una consulta iba a un experto como mucho.** La lectura replicada de la `v1.9.0` pide a `k`
   réplicas, pero filtra por **el mismo modelo**: sirve para latencia de cola, no para calidad.

## Decisión

### 1. La skill declarada ordena, no sólo filtra

`ExpertSelection` gana un campo `declares_skill`. `compare` lo pone **antes** que la latencia:

```rust
right.declares_skill.cmp(&left.declares_skill)          // el especialista primero
    .then_with(|| left.estimated_latency_ms.total_cmp(&right.estimated_latency_ms))
    .then_with(|| left.handle.id.cmp(&right.handle.id))
```

Con una consulta **sin** skill vale `false` para todos y el orden es exactamente el de antes: la
regla no puede alterar el camino que ya funcionaba. Hay un test que lo fija comparando la lista de
latencias con su versión ordenada.

Un experto más lento pero especialista gana a uno más rápido y generalista. Es deliberado: un
generalista barato que no sabe de lo que se le pregunta no es una respuesta más rápida, es una
respuesta peor.

### 2. `--skill-top-k`: reclutar `k` modelos distintos en paralelo

Con `--skill-top-k N` (por omisión **1**) y una consulta en la que la skill **elige** —el cliente no
nombró modelo—, el ingress toma hasta `N` expertos con **modelos distintos** que cubren la misma
especialidad, lanza las peticiones a la vez y devuelve la primera que acierta. La respuesta declara
`skill_moe: N` y `skill_moe_models`.

| | Lectura replicada (`v1.9.0`) | Skill-MoE (`v2.2.0`) |
| --- | --- | --- |
| Qué se pide | `k` réplicas del **mismo** modelo | `k` modelos **distintos** con la misma skill |
| Qué se compra | Latencia de cola | Calidad de respuesta |
| Qué cuesta | `k` veces el cómputo | `k` veces el cómputo |
| Se activa con | `--replicated-read-fanout` | `--skill-top-k` |
| Campo en la respuesta | `replicated_read` | `skill_moe` |

Ninguna sustituye a la otra y no se combinan: si hay carrera de especialistas, gana esa; la
replicación se queda para cuando los candidatos comparten modelo.

## Lo que se rechazó, y con qué evidencia

### «Inferir la skill a partir del `model_id`»

El ticket lo pedía y se **implementó y se retiró**:

- Con un modelo explícito, la skill sólo sirve para **filtrar**. Asignar la skill que el propio
  modelo declara hace que la consulta siempre pase el filtro: no puede seleccionar a otro experto,
  sólo puede **dejar pasar lo que antes se rechazaba**.
- El test `con_modelo_explicito_la_skill_sigue_filtrando_y_no_redirige` existe justo para impedir
  eso. Con el cambio, pedir matemáticas a un experto que declara `code` devolvía `200` en lugar de
  `404`.

Un cambio que sólo puede debilitar una comprobación no es una mejora.

### «Descartar la etiqueta clasificada si no está en el vocabulario del operador»

También implementado y retirado. La idea era evitar que un operador con skills `chat`/`vision`
recibiera `404` en toda consulta clasificada como `math`. El efecto medido fue peor:

- Sin skill en la consulta, **cualquier** experto la atiende (así funciona `matches`). Un nodo local
  de `chat` contestaba a una pregunta de derivadas en vez de dejar que el descubrimiento encontrara
  al especialista.
- Se cambiaba un `404` correcto por un `200` incorrecto. Un descubrimiento que falla se nota; una
  respuesta del modelo equivocado, no.

La deuda real —que el vocabulario del operador y las tres etiquetas del clasificador pueden no
coincidir— se queda en el `404`, que ya lista las especialidades declaradas.

## Lo que este ADR **no** afirma

**Esto no es Skill-MoE en el sentido del paper.** La inferencia de skill a nivel de instancia,
`gradient-free`, no está implementada: `classify_skill` compara subcadenas contra tres listas de
palabras. La diferencia entre una tabla de palabras y un modelo entrenado es la misma que entre un
`lookup` y un aprendizaje, y llamarlo «Skill-MoE» sin decirlo sería el tipo de exageración que
`docs/research/01-ncm-vs-diffusion-vs-tokenization.md` documenta y que este repositorio evita.

El **mecanismo de reclutamiento** sí es el del paper: `k` especialistas en paralelo y gana el
primero que acierta. Lo que falta es el clasificador que decide *qué* especialistas, y eso depende
de un modelo que el repositorio no tiene ni puede entrenar sin datos anotados por skill.

Tampoco hay **agregador**: se devuelve la respuesta del primero que acierta, no una fusión. Votar o
concatenar exige un criterio de calidad que aquí no se puede medir; sin él, fusionar es elegir al
azar con más pasos.

## Coste medido

| Escenario | Coste |
| --- | --- |
| `--skill-top-k 1` (omisión) | Idéntico al anterior: una petición a un experto |
| `--skill-top-k 2` | Dos peticiones en paralelo; el perdedor se cierra en local y recibe `POST /v1/cancel` |
| `--skill-top-k 8` (techo) | Ocho peticiones; el techo existe para que un valor absurdo no sea una negación de servicio autoinfligida |

La latencia **no** mejora: se queda en la del más rápido de los `k`. Lo que mejora es la
probabilidad de que la respuesta venga del especialista correcto.

## Verificación

| Test | Qué demuestra |
| --- | --- |
| `el_especialista_gana_al_generalista_aunque_este_mas_cerca` | El ranking nuevo: con el especialista deliberadamente más lento, gana él |
| `sin_skill_en_la_consulta_manda_la_latencia_de_siempre` | Sin skill, el orden es el de antes |
| `el_reclutamiento_skill_moe_pide_a_dos_especialistas_a_la_vez` | Tres nodos, `--skill-top-k 2`: la respuesta declara `skill_moe: 2` con dos modelos distintos |
| `sin_skill_top_k_la_consulta_va_a_un_solo_especialista` | Control: con `1` no aparece `skill_moe` |
