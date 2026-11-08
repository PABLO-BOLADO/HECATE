# Capa 5 · `self_correction` — cuándo se dispara y cuándo no

> **Cifra:** **0** revisiones disparadas en las 28 peticiones del A/B, con **28** comprobaciones
> del umbral.
>
> Fuente: `examples/bus-overhead-v81.json` → `con_bus.bus_informe.self_correction`.

## Qué mide

Cuántas veces el tejido, al ver una respuesta con **confianza por debajo de 0,70**, pide una segunda
opinión antes de devolverla. Es la capa que distingue *responder* de *revisar lo que se va a
responder*.

## La regla, que es una línea de código y una decisión

```rust
pub const UMBRAL_REVISION: f64 = 0.7;
```

`revisar_capa5(prompt, status, value)` se llama al final de `complete()`, **antes** de anotar la
calidad. Si la confianza es menor que el umbral **y existe un revisor** (otra célula viva con nota
suficiente), se pide revisión y el contador sube.

## Por qué dio 0, y por qué el 0 es correcto

Las 28 peticiones del A/B son cortas y la única célula en la pizarra es la local, que responde con
confianza alta. **No hay nada que revisar y no hay quién revise** — las dos condiciones fallan a la
vez, y la capa no se dispara.

Un 0 que significa «no hacía falta» es distinto de un 0 que significa «no está cableada». La prueba
de que está cableada es el test de unidad del umbral (dispara por debajo de 0,70, no dispara por
encima), y la prueba de que llega al camino es que `revisar_capa5` se llama desde `complete()`.

## Lo que este 0 no autoriza a decir

No autoriza a decir «la autocorrección funciona». Autoriza a decir **«la capa está en el camino y
las condiciones para que actúe no se han dado en este banco»**. Es el mismo cuidado que R87 exige
con los ejes: la cifra es 0 y el cuello tiene nombre — **un solo `Specialist` revisando y confianzas
altas en tareas fáciles**.

El plan: un banco con tareas difíciles que fuercen confianzas por debajo de 0,70, y dos células con
nichos distintos para que haya revisor.

## Cómo se comprueba

```bash
grep -n "UMBRAL_REVISION" crates/core/hecate-node/src/cableado.rs
grep -n "revisar_capa5" crates/core/hecate-node/src/ingress.rs
curl -s localhost:8080/health | jq .tissue.bus.self_correction
```
