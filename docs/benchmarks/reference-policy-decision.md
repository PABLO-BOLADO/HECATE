# La referencia: el ticket confunde dos mecanismos, y el que se puede revertir no es el que cuesta

> Ticket 5 del prompt 62. La premisa es **falsa por conflación**: los 0,68 puntos salen de un
> experimento del arnés, no del camino de la petición. Revertir la referencia en `ingress` sería
> arreglar un coste que no existe ahí.

## Lo que dice el ticket

> `PoliticaDeRepartoConReferencia` está en `ingress`. Medida con el juez nuevo: 0,5577 frente a
> `constante = 0,5645`. Cuesta 0,68 puntos. Gana 0 tareas de 140, empata 131, pierde 9.

Los números son correctos. La atribución no.

## De dónde salen realmente los 0,5577

De `metrica_21_ab_intercalado_de_politicas`, y dentro de ella de una función llamada
`elecciones_con_referencia` (`four_metrics.rs:4850`). Lo que hace:

```rust
for fuera in tareas {
    let resto: Vec<&'static Tarea> = tareas
        .iter()
        .filter(|tarea| tarea.id != fuera.id)
        .copied()
        .collect();
    // ... construye una política con la referencia del RESTO y elige célula para `fuera`
}
```

Es un experimento **leave-one-out de enrutado**: se saca una tarea, se construye una política con
las referencias de las demás y se ve qué célula elegiría. Es una idea razonable y **está falsada**:
0,5577 contra 0,5645 de la constante.

Pero eso **no es el camino de la petición.** Es un arnés de medida con su propia política.

## Qué hace la referencia en `ingress`, que es otra cosa

`ingress.rs::medir_calidad` construye la nota con su origen:

```rust
let politica = PoliticaDeRepartoConReferencia::nueva("");
let nota = politica.puntuar(referencia, valor);
self.reliability.registrar_calidad_con_prompt_y_nota(peer, prompt, nota);
```

La referencia **no elige célula** aquí. Cambia la *confianza* de la nota, y con ella cuánto pesa la
observación en la EWMA y en el estimador bayesiano. La constante que lo gobierna:

```rust
pub const CONFIANZA_SIN_REFERENCIA: f32 = 0.30;
```

Sin referencia, una nota pesa como mucho 0,30. Con referencia, pesa entera. No hay ninguna vía por la
que esto cueste 0,68 puntos: lo único que cambia es **cuánto tarda la fiabilidad en adaptarse**.

Y está medido en el test que ya existía:

```text
una_nota_con_referencia_pesa_mas_que_una_sin_ella   -> cociente 1,8 con, < 1,8 sin
la_referencia_no_puede_subir_la_confianza_de_una_nota_sin_referencia
una_peticion_sin_referencia_se_comporta_exactamente_como_antes
la_referencia_viaja_en_la_peticion_reenviada
```

## Re-medición tras activar el juez (ticket 4)

`metrica_21`, 140 tareas, 6 células, intercalado (`discrepancia 0.00e0`):

| política | score | tokens | desvíos | coste |
| --- | --- | --- | --- | --- |
| constante | **0,5645** | 11,8 | 0 | 45,37 |
| `utility_matching` | 0,5282 | 15,5 | 60 | 55,79 |
| con referencia (umbral 0,60) | 0,5577 | 12,8 | 9 | 48,86 |
| con referencia (umbral 0,90) | 0,5645 | 11,8 | 0 | 45,37 |

**Idénticas a las de la v3.8.1.** Y tenía que ser así: `metrica_21` es un arnés que construye sus
propias matrices; no pasa por `IngressState` ni por el juez que se acaba de activar. Esperar que
cambiaran sería esperar que un test cambiara porque se tocó otro sitio.

## La decisión

**No se revierte nada, porque no hay nada que revertir en `ingress`.** Lo que el ticket llama «la
referencia» son dos objetos distintos:

| objeto | dónde vive | ¿cuesta puntos? | decisión |
| --- | --- | --- | --- |
| política leave-one-out con referencias ajenas | arnés `metrica_21` | **sí: 0,68** | queda **falsada y documentada**; no se activa |
| confianza de la nota según haya referencia | `ingress.rs::medir_calidad` | **no** | **se queda** |

Revertir la segunda a «opt-in» significaría **ignorar la referencia cuando llega**, que es peor que
no tenerla: el cliente paga el coste de enviarla y el nodo la tira. Y no arreglaría los 0,68 puntos,
porque esos vienen de otro sitio.

## Lo que sí queda cerrado

La fila de umbral 0,90 es **la constante disfrazada** —mismos 0,5645, mismos 11,8 tokens, mismos p50
y p95— porque con ese umbral la política nunca toma un desvío. La causa ya estaba escrita: el umbral
exige 8 victorias sin derrota y `registrar_puntuaciones` cuenta **el empate como derrota**.

Presentar esa fila como «la referencia no empeora nada» sería presentar un cero por construcción. Por
eso no se presenta.

## Criterio de detención del ticket

«Si revertirla rompe tests existentes, detente y reporta.» No aplica: no se revierte. Y los cuatro
tests de la referencia en `ingress` siguen en verde sin tocarlos.
