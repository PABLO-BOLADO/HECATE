# Veinte nodos, tres especialistas por consulta: dónde está el punto de ruptura (no está)

- **Fecha:** 2026-10-29
- **Versión:** 3.3.0
- **Tests:** `crates/core/hecate-node/tests/scale.rs::veinte_nodos_atienden_cien_peticiones_con_tres_especialistas` y `::diez_nodos_atienden_cien_peticiones_repartidas`
- **Máquina:** una, loopback, binario de depuración

## 1. Por qué este documento existe

El test de diez nodos existía desde la `v3.1.0` (`docs/benchmarks/scale-10.md`). El README dice
«2–100 machines» y la deuda seguía siendo la misma: entre diez y cien no hay medida, hay una cifra
escrita. Veinte es el siguiente escalón que se puede levantar en una máquina doméstica, y esta vez
con el camino **completo** de reclutamiento por skill, que el test de diez no ejercitaba.

## 2. Qué cambia respecto del test de diez

No es el mismo test con más nodos. En el de diez, cada petición **nombra** el modelo que quiere: el
router elige un destino y el coste es un reenvío. Aquí la petición **no** nombra modelo:

1. `resolve_skill` clasifica el prompt (`escribe una funcion en rust` → `code`, heurística léxica).
2. El operador ha declarado `--skill ncm-pN=code` para los diecinueve modelos remotos.
3. Con `--skill-top-k 3` el ingress **recluta tres especialistas distintos** y corre una carrera con
   los tres, quedándose con la primera respuesta.

Es el camino completo —clasificar, seleccionar, reclutar, correr y agregar— sobre veinte procesos.

### Por qué no hace falta gossip ni mDNS

`--skill modelo=skill` en la cabeza etiqueta los modelos **remotos** por nombre: `build_registry`
pone en cada experto remoto la skill que el operador declaró para su modelo. Sin esas declaraciones
el router no sabría que `ncm-p7` es de código. Con ellas, el test no depende de un anuncio ni de un
descubrimiento: es determinista.

## 3. Lo medido

| Métrica | 10 nodos | 20 nodos, top-k 3 |
| --- | --- | --- |
| Procesos | 10 (1 cabeza + 9 pares) | **20** (1 cabeza + 19 pares) |
| Peticiones | 100 | 100 |
| Modelo nombrado en la petición | sí, por turno | **no** (selección por skill) |
| Especialistas por consulta | 1 | **3** |
| Éxito | 100/100 | **100/100** |
| p50 | 2,93 / 3,41 ms (dos ejecuciones) | **3,66 – 4,65 ms** |
| p95 | 8,80 / 9,46 ms | **5,35 – 9,69 ms** |
| p99 | no medido | **9,15 – 21,24 ms** |
| Duración del test | 5,3 s | **11,4 s** (arrancar veinte procesos es la mitad) |

Las cifras son de **dos ejecuciones de cada test** el mismo día, no del mejor de diez intentos. La
dispersión entre ejecuciones (p95 de 5,35 a 9,69 ms en el mismo binario) es del mismo orden que la
diferencia entre los dos tamaños, y eso ya dice algo: **con estos números no se puede afirmar que
veinte nodos sean más lentos que diez.**

## 4. El punto de ruptura no aparece

El ticket pedía documentarlo «si el p95 supera los 100 ms». **No lo supera**: el peor p95 medido es
9,69 ms, un orden de magnitud por debajo del umbral. Con el alcance de esta prueba no hay punto de
ruptura que documentar, y decir lo contrario sería inventarlo.

Lo que sí se puede afirmar y lo que no:

- **Se puede afirmar** que el ingress sirve cien consultas repartidas entre diecinueve vecinos, con
  tres especialistas concurrentes por consulta, sin un solo fallo, y que el reclutamiento **rota**:
  el test exige más de tres modelos distintos reclutados en las cien consultas, así que no está
  midiendo la misma terna cien veces.
- **No se puede afirmar** que veinte nodos escalen como diez. La diferencia observada cabe dentro
  del ruido, y el ruido lo pone una sola máquina con veinte procesos compitiendo por los mismos
  núcleos.

## 5. Lo que este documento NO afirma

- **No mide el modelo.** El motor es `--mock-backend`: no genera texto. Lo que se mide es el coste
  del andamio —clasificar, seleccionar entre diecinueve, serializar, abrir tres conexiones HTTP en
  loopback y quedarse con la primera—. Con motores reales, tres especialistas por consulta cuestan
  **tres veces el cómputo** y eso no aparece en ninguna cifra de aquí.
- **No mide una red.** Loopback no tiene RTT ni pérdida. El reclutamiento de tres especialistas
  añade dos RTT más por consulta en una LAN real, y eso tampoco está aquí.
- **No mide una flota heterogénea en latencia.** Igual que en el test de diez, los pares entran al
  registro sin `latency_ms` y todos reciben `UNKNOWN_PEER_LATENCY_MS`. La latencia **declarada**
  sigue sin poder variarse desde la línea de órdenes.
- **No mide cien máquinas.** Ni la mitad. Veinte procesos en una máquina no dicen nada sobre cien
  máquinas, y el gossip epidémico a esa escala sigue sin existir
  (`docs/architecture/v3-ingress-federation.md` §11.1).
- **No mide memoria.** Veinte procesos de un binario de depuración consumen lo suyo; no se ha
  perfilado y no se publica.

## 6. Reproducir

```bash
cargo test -p hecate_node --test scale -- --nocapture
```

```
escala · 10 nodos · 100 peticiones · exitos 100/100 · p50 2.93 ms · p95 8.80 ms
escala · 20 nodos · top-k 3 · 100 peticiones · exitos 100/100 · p50 4.65 ms · p95 9.69 ms · p99 21.24 ms
```
