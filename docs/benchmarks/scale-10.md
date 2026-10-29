# Diez nodos, cien peticiones: la primera medida por encima de cuatro procesos

- **Fecha:** 2026-10-29
- **Versión:** 3.1.0
- **Test:** `crates/core/hecate-node/tests/scale.rs::diez_nodos_atienden_cien_peticiones_repartidas`
- **Máquina:** una, loopback, binario de depuración

## 1. Por qué este documento existe

El `README.md` dice «2–100 machines». Lo medido hasta la `v3.0.0` eran **tres o cuatro procesos en
loopback**, y `docs/audit/divergences.md` §2.4 lo señalaba: entre 10 000 y 100 no hubo análisis,
hubo un cambio de cifra. Esto no llega a cien máquinas, pero por primera vez se ejecuta **diez
procesos reales** y se publica el número.

## 2. La premisa del ticket era parcialmente falsa

El ticket pedía «10 procesos con latencias simuladas distintas (10 ms, 20 ms, …, 100 ms)».

**No se puede hacer desde la línea de órdenes.** `--ingress-seed` acepta `id=url[,modelo]`, y la
estructura que lo recibe (`IngressSeed` en `main.rs`) tiene cuatro campos: identificador, host,
puerto y modelo. No hay campo de latencia. Un par declarado a mano entra al registro **sin**
`latency_ms`, así que `build_registry` le asigna `UNKNOWN_PEER_LATENCY_MS` (`1.0`) a todos por
igual.

Lo que sí se puede —y es lo que se mide— es diez procesos con **modelos distintos**, para que el
router tenga que elegir de verdad entre nueve vecinos. Una flota heterogénea en latencia sigue sin
medirse, y eso se dice aquí en vez de inventar los números.

## 3. Por qué modelos distintos y no nueve copias

Porque el router es **determinista**: con nueve pares idénticos el desempate es latencia (igual),
luego identificador, luego nodo, así que las cien peticiones irían todas al mismo par y ocho
procesos estarían de adorno. Eso mediría un `if`, no un enrutado. Con nueve modelos distintos y
pidiendo cada modelo por turno se ejercitan los diez procesos.

## 4. Lo medido

| Métrica | Valor |
| --- | --- |
| Procesos | **10** (1 cabeza + 9 pares) |
| Peticiones | **100**, repartidas por turno entre los 9 modelos |
| Éxito | **100/100** |
| p50 | **0,88 ms** |
| p95 | **15,68 ms** |
| Duración total del test | 5,34 s (incluye arrancar 10 procesos) |

## 5. Lectura honesta de la tabla

- **El p50 no mide el modelo.** El motor es `--mock-backend`: no genera texto real. Lo que mide es
  el coste de un ingress que elige entre nueve vecinos vivos, serializa el cuerpo, abre una conexión
  HTTP en loopback y lee la respuesta. Es el coste del **andamio**, no del cómputo.
- **El p95 es casi 18 veces el p50**, y la causa no está identificada. Los candidatos son el
  calentamiento del sistema operativo, la recolección del ejecutor de Tokio y las conexiones que se
  abren y cierran por petición (el cliente de prueba no reutiliza). No se atribuye a nada en
  concreto porque no se ha medido; queda como pregunta abierta y no como explicación.
- **Nueve pares y una cabeza no son un clúster de diez iguales.** El test es una estrella, no una
  malla: mide un ingress con nueve vecinos, no diez nodos hablando entre sí.
- **Todo en una máquina.** Diez procesos compitiendo por los mismos núcleos. Una red real añadiría
  RTT y varianza que aquí no existen.

## 6. Lo que este documento NO afirma

- **No afirma que el sistema escale a 100 máquinas.** Diez procesos en loopback no dicen nada sobre
  cien máquinas con RTT real, y el gossip epidémico a esa escala sigue sin existir
  (`docs/architecture/v3-ingress-federation.md` §11.1).
- **No afirma que el enrutado reparta carga.** Reparte porque el test **pide modelos distintos**. Con
  nueve vecinos idénticos, todas las peticiones van al mismo: no hay balanceo, hay orden
  determinista. Es una diferencia importante y no se disimula.

## 7. Reproducir

```bash
cargo test -p hecate_node --test scale -- --nocapture
```

```
escala · 10 nodos · 100 peticiones · exitos 100/100 · p50 0.88 ms · p95 15.68 ms
```
