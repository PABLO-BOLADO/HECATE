# ADR 0019 · Verificar al par y elegir entre especialistas

- **Estado:** aceptado (una parte rechazada, con evidencia)
- **Fecha:** 2026-10-28
- **Fase:** `v2.3.0`
- **Cierra:** los dos huecos «nadie verifica lo que un par contesta» y «Skill-MoE sin agregador» de `STATUS.md` §4.1 y §4.2

## Contexto

Dos deudas que la `v2.2.0` dejó escritas con nombre y apellidos:

1. **El anuncio de un par era una declaración, no una prueba.** `build_registry` construye el
   registro con lo que cada nodo dice de sí mismo. Si el par estaba caído, el fallo aparecía como
   `502` en el reenvío, después de pagar el viaje.
2. **`--skill-top-k` no agregaba nada.** Reclutaba `k` especialistas y se quedaba con el primero
   que acertaba. Llamarlo «MoE» era, como poco, generoso.

## Decisión 1 · Sondear el par antes de reenviar

`GET /health` al ingress del par, antes de mandarle trabajo. Si no contesta `2xx`, se descarta, se
cuenta en `peers_rejected` y se busca otra réplica. Si no queda ninguna, **`502`** y no `404`.

### Dónde vive, y por qué no donde pedía el ticket

El ticket pedía un `async fn verify_peer` en `mesh_router::expert_router.rs`. **Ese crate no tiene
tokio** y su documentación lo dice explícitamente:

```toml
# crates/core/mesh-router/Cargo.toml
[dependencies]
mesh_scheduler.workspace = true
serde.workspace = true
serde_json.workspace = true
thiserror.workspace = true
```

`ExpertRouter::route` es una función **pura** de decisión: el registro se le pasa construido. Esa
pureza es lo que la hace determinista y probable en un test unitario sin red. Meter un `async fn`
allí habría roto la propiedad para ganar nada, porque la E/S ya está en `hecate-node`.

La verificación vive en `IngressState::confirmar_par`, junto al resto del código que habla HTTP con
pares.

### Cuándo **no** se sondea

Con `--replicated-read-fanout > 1` o `--skill-top-k > 1` ya hay una carrera: si el par está muerto,
su intento falla rápido y gana otro. El sondeo previo no compra nada y cuesta un RTT.

**No es una hipótesis.** `la_lectura_replicada_devuelve_la_del_par_rapido` falló con la primera
versión, que verificaba siempre: con un par que tarda 600 ms en contestar, la petición pasó de
~250 ms a **1,03 s**. El umbral del test es 400 ms; el RTT del `health` lo duplicaba.

La primera versión se implementó, se midió, se revirtió y aquí queda el número. Un sondeo que sólo
añade latencia donde ya hay tolerancia es peor que no sondear.

## Decisión 2 · Elegir entre especialistas, no fusionarlos

`--skill-aggregate` con dos valores:

| Valor | Qué hace | Latencia |
| --- | --- | --- |
| `first` (**omisión**) | Gana el primero que acierta; los demás se cancelan | la del más rápido |
| `longest` | Se espera a todos y se elige el `text` más largo | la del más lento |

Por omisión `first`, por el mismo motivo que el códec por omisión es `json`: encender un cambio de
latencia sin querer sería peor que no tenerlo.

### Lo que este ADR **no** afirma: no hay fusión

Un MoE de verdad combina las salidas: suma activaciones ponderadas por puertas, o vota tokens con
las probabilidades. Aquí las respuestas son **texto de modelos distintos** y no se pueden combinar
sin volver a pasar por un modelo —que sería otro modelo, no una suma— ni puntuar sin una métrica de
calidad que el repositorio no tiene.

Dos decisiones concretas:

- **No se concatenan los textos.** Pegar dos respuestas produce algo que ninguno de los dos modelos
  habría dicho. Presentarlo como «la respuesta del enjambre» sería inventar una garantía.
- **«La más larga» es una heurística comprobable, no una medida de calidad.** En el caso típico
  acierta; la respuesta más larga puede ser la que se fue por las ramas. Se elige porque es
  determinista y verificable, y se declara en la respuesta (`skill_moe_agreement`,
  `skill_moe_discarded`) para que nadie lo confunda con una fusión.

Un agregador con criterio de calidad queda como deuda con su condición: una métrica medible de
calidad de respuesta.

## Un defecto del servidor que la verificación destapó

Al implementar el sondeo, un par **vivo** parecía muerto. La causa no estaba en la verificación:

`read_request` exigía `Content-Length` en **todas** las peticiones, incluido un `GET /health`. Un
`GET` no tiene cuerpo y omitir la cabecera es HTTP válido (RFC 9110 §8.6), que es lo que hace el
cliente del crate. Al no encontrarla, devolvía error y `handle_connection` **cerraba sin responder**:
el cliente veía un socket cortado, indistinguible de un nodo caído.

Arreglado en dos partes:

1. `Content-Length` sólo se exige en `POST`, `PUT` y `PATCH`.
2. Una petición mal formada recibe **`400` con el motivo** en vez de un cierre mudo.

**Por qué ningún test lo detectó**: el test que cubría `/health` mandaba `Content-Length: 0` a
mano. Un instrumento que escribe lo que el servidor espera no prueba que el servidor acepte lo que
un cliente real manda. Es la misma lección que el eco de `network_emulation.rs` en la `v2.2.0`,
otra vez.

## Verificación

| Test | Qué demuestra |
| --- | --- |
| `un_par_anunciado_que_esta_caido_se_descarta_antes_de_reenviar` | `502`, `peers_rejected ≥ 1`, sin reenviar |
| `un_par_vivo_si_recibe_la_peticion` | Control positivo: la verificación no rechaza a los vivos |
| `la_lectura_replicada_devuelve_la_del_par_rapido` | El sondeo **no** se paga cuando hay carrera |
| `un_get_sin_content_length_se_atiende_y_no_se_cierra_en_silencio` | El defecto del servidor, fijado |
| `una_peticion_mal_formada_recibe_un_400_y_no_un_cierre_mudo` | El motivo llega al cliente |
| `el_agregador_se_queda_con_la_respuesta_mas_larga` | `Hola` + `Hola mundo` → `Hola mundo` |
| `con_respuestas_identicas_el_agregador_lo_declara_unanime` | Distingue consenso de elección |
| `por_omision_gana_el_primero_que_acierta_y_no_se_espera_al_lento` | `first` no espera al lento |
