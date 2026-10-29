# Enjambre contra nodo único: qué se puede medir y qué no

> **Este documento no publica la comparación que pedía el ticket, porque esa comparación no se
> puede hacer con lo que hay.** Publica la que sí se puede, con sus números, y dice exactamente
> qué falta para la otra.

---

## 1. La premisa del ticket era falsa, por dos motivos independientes

El ticket pedía: «configura 3 nodos con el mismo modelo (mock backend) **pero distintas semillas**
para simular expertos», envía las 100 tareas al enjambre y al nodo único, y compara.

### Motivo 1: el mock no tiene semilla

`crates/core/mesh-worker-net/src/backend/mock.rs` declara exactamente tres constructores:

```rust
pub fn new(name: impl Into<String>) -> Self
pub const fn with_latency(mut self, latency: Duration) -> Self
pub const fn failing(mut self) -> Self
```

No hay `with_seed`, y `complete()` genera siempre la misma forma:

```rust
let text = (0..tokens).map(|index| format!("t{index}")).collect::<Vec<_>>().join(" ");
```

Tres nodos con `--mock-backend` son **tres copias exactas**. No hay «distintas semillas» que
configurar: la bandera no existe (`git grep '"--seed"'` sobre `main.rs` no devuelve nada).

### Motivo 2: el banco de calidad no es importable desde `tests/rust`

El ticket apuntaba a `tests/rust/tests/quality_swarm.rs`. Ese directorio es el crate
`mesh-integration-tests`, y `benchmark_quality` vive dentro del **binario** `hecate-node`,
compilado bajo `#[cfg(test)]`. Un test de integración de un paquete con sólo `[[bin]]` no puede
importar los módulos del binario: no hay `[lib]`. Por eso `tests/hybrid.rs` habla con los nodos
por procesos, no por `use`.

## 2. Por qué la comparación, tal como se pedía, daría un empate por construcción

Con los tres nodos devolviendo la misma cadena, el agregador `quality` tiene tres candidatas
idénticas. Elegir entre iguales no puede mejorar nada:

| Configuración | Aciertos del juez | Aciertos del azar | ¿Gana el juez? |
| --- | --- | --- | --- |
| 100 tareas × 3 candidatas **idénticas** | 100/100 | **100,00** | **No** |

Esa fila está medida y fijada como aserción (`cuando_todas_las_candidatas_son_iguales_el_juez_gana_lo_mismo_que_el_azar`).
Montar tres procesos, medirlos y presentar el resultado como «el enjambre no bate al nodo único»
sería una conclusión sobre el andamio, no sobre el diseño.

## 3. Lo que sí se puede medir, y se mide

La pregunta que tiene sentido con lo que hay es: **¿el juez elige mejor que no elegir, cuando las
candidatas son distintas?** Eso es falsable, y sobre cien tareas y cinco categorías da esto:

| Categoría | Tareas | Aciertos del juez | Aciertos del azar | Margen |
| --- | --- | --- | --- | --- |
| Matemáticas | 20 | 20/20 | 10,00 | +10,00 |
| Código | 20 | 20/20 | 10,00 | +10,00 |
| Conocimiento | 20 | 20/20 | 10,00 | +10,00 |
| Creatividad | 20 | 20/20 | 10,00 | +10,00 |
| Razonamiento | 20 | 20/20 | 10,00 | +10,00 |
| **Total** | **100** | **100/100** | **50,00** | **+50,00** |

Con dos candidatas por tarea —la referencia y una respuesta ajena— el juez acierta **siempre** y el
azar la mitad. Se publica el desglose porque un juez que acertara en matemáticas y fallara en
razonamiento tendría un sesgo que el promedio escondería; aquí no lo hay, y eso también es un
resultado que hay que poder leer.

Cifras fijadas como aserciones en `desglose_por_categoria_sobre_las_cien_tareas`.

## 4. Qué falta para la comparación que pedía el ticket

Tres cosas, en orden de esfuerzo:

1. **Nodos que respondan distinto.** O bien servir modelos diferentes de verdad —lo que exige
   pesos, que es el problema de la NCM—, o bien un *stub* de backend con semilla. Lo segundo es
   barato y honesto **si se etiqueta como lo que es**: un instrumento que fabrica respuestas
   distintas para poder probar el agregador, no una medida de calidad.
2. **Un `[lib]` en `hecate-node`,** o mover el banco a un crate propio, para que un test de
   integración pueda usar el evaluador. Hoy el banco vive en el binario y sólo lo alcanzan sus
   propios tests.
3. **El `--skill-aggregate quality` cableado en ese test**, con nodos reales, para que la medición
   cubra el camino de la petición y no sólo el evaluador.

Ninguna de las tres es difícil; las tres son cambios con consecuencia y no caben en un ticket de
medición. Se dejan escritas para que el siguiente ticket sepa qué construir.

## 5. Reproducir

```bash
cargo test -p hecate_node benchmark_quality
```

El desglose por categoría está en
`desglose_por_categoria_sobre_las_cien_tareas`; el caso de empate, en
`cuando_todas_las_candidatas_son_iguales_el_juez_gana_lo_mismo_que_el_azar`.
