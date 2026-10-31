# La salud de una célula: qué puede servir ahora, no qué sabe hacer

> Ticket 9 del prompt 47. Implementación: `crates/core/mesh-orchestrator/src/cell_health.rs`
> (25 tests) y su publicación en `hecate-node` (`/health`, 3 tests más).
>
> El `ExpertProfile` del ticket 2 describe lo que una célula **sabe hacer**, medido una vez. La cascada
> conformal del ticket 6 decide si su respuesta es fiable. **Ninguno de los dos sabe si la célula está
> en condiciones de atender**: un nodo con la CPU al 95 %, la VRAM llena o el disipador a 94 °C sigue
> teniendo el mismo perfil y la misma confianza típica, y sin embargo es una mala elección ahora mismo.

## 1. La premisa del encargo, y qué tiene de discutible

El ticket pedía «multiply ODAR `mu` by `health_score`». Aplicado tal cual, **confunde dos cosas**:

| | Qué mide |
| --- | --- |
| **Calidad** | lo buena que es la respuesta |
| **Salud** | la probabilidad de poder entregarla |

Un nodo al 50 % de CPU libre produce respuestas **igual de buenas** que al 0 %; lo que cambia es que
tarda más y arriesga no terminar. Multiplicar la calidad por la salud diciendo «sus respuestas valen la
mitad» es falso: valen lo mismo, **si llegan**.

Lo que sí es correcto es multiplicar por la **probabilidad de servir**, porque la calidad *esperada* de
una célula es su calidad por la probabilidad de entregarla:

```text
E[calidad] = calidad x P(servir esta peticion sin degradarse)
```

Por eso `factor_de_calidad()` **no** es un índice de salud cualquiera: es la probabilidad declarada de
servir, y está documentado como tal en el código.

### La aritmética del «3×» del ticket no sale

El ticket pedía que, con dos células idénticas y salud 1,0 frente a 0,5, la sana se eligiera «~3×
más». Con multiplicación lineal:

```text
calidad esperada sana    = mu * 1.0 = 0.8
calidad esperada enferma = mu * 0.5 = 0.4
cociente                 = 2.0
```

**Es exactamente 2×, no 3×.** El 3× exigiría una no-linealidad que el ticket no define, y publicarlo
habría sido inventar el resultado. El test
`dos_celulas_identicas_con_salud_uno_y_medio_pesa_el_doble_la_sana` fija la cifra real.

La propiedad general que **sí** se sostiene, y que es la que hace útil el mecanismo: con la misma
`mu`, el cociente de calidades esperadas es `1 / salud`. Está en
`el_cociente_entre_una_sana_y_una_enferma_es_el_inverso_de_la_salud`.

## 2. El score es el mínimo de los márgenes, no la media

```text
score = min(1 - cpu, ram_libre, vram_libre, margen_termico)
```

**El mínimo y no la media**, y esa es la decisión de diseño que importa: una célula con CPU de sobra y
la VRAM al 100 % **no puede** servir un modelo que no cabe, por mucha CPU libre que tenga. Promediar
daría 0,55 («medio bien») cuando la verdad es 0,10 («no cabe»). El mínimo es el recurso que manda.

| Sensor | Cuándo penaliza | Qué pasa si falta |
| --- | --- | --- |
| CPU | lineal desde el 0 % de carga | siempre se mide |
| RAM libre | lineal desde el 100 % libre | siempre se mide |
| VRAM libre | lineal, sólo si hay GPU | `None` **no penaliza** |
| Temperatura | 1 por debajo de 85 °C, 0 a 95 °C | `None` **no penaliza** |

**Un sensor ausente no es una célula de segunda clase.** Castigar por no tener termómetro convertiría
un portátil normal en un nodo siempre degradado. `None` es «no se mide» y no entra en el mínimo.

## 3. Los dos factores

| Factor | Fórmula | Para qué |
| --- | --- | --- |
| `factor_de_calidad` | `max(score, 0.05)` | multiplica la calidad esperada |
| `factor_de_latencia` | `clamp(1 / score, 1, 20)` | multiplica la latencia esperada |

**El suelo de 0,05** existe porque un factor cero significaría «no la elijas jamás», y con dos células
igual de degradadas el router se quedaría **sin ninguna** que elegir. El suelo mantiene el orden entre
células sin cerrar la puerta.

**El tope de 20× en latencia** existe porque una célula al 0,1 % daría 1000× y los cálculos de coste
perderían el sentido.

**El uptime no entra en el score** a propósito: un nodo recién arrancado **no está enfermo**, está frío
de caché. Penalizar la edad haría que perdiera tráfico justo cuando está más libre. Se publica porque el
lavado de caché sí interesa al compresor de contexto, que decide en otro sitio.

## 4. La integración, y las tres cosas que se cablearon

1. **`CellHealth` en `IngressState`**, tras un `std::sync::Mutex` (escribir cinco números no es esperar
   a nada, así que no hace falta `tokio::sync`).
2. **`publicar_salud` desde el bucle del guardián.** El guardián ya muestrea `HostMetrics`; la salud se
   publica **en ese mismo muestreo** y no en un segundo bucle, porque dos muestreos del mismo sistema
   con intervalos distintos acaban discrepando y entonces `/health` diría una cosa y la decisión de
   ceder el nodo otra.
3. **`calidad_ajustada_por_salud` en el punto donde se construye el registro de expertos.** La calidad
   del par se multiplica por la salud **de esta célula**, que es la que puede no llegar a tiempo.

### Por qué sólo se corrige la parte local

Los pares remotos publican su propia salud y el enrutado entre nodos la recibe por gossip, que es un
cambio de contrato. Corregir aquí la calidad de un par remoto con la salud **de este** nodo sería
restar mérito al vecino por culpa propia, que es peor que no corregir.

Y sigue la regla del ticket 4: **`None` no se convierte en cero.** Un par sin calidad medida sigue
devolviendo `None` después de la corrección. La salud corrige una medida; no la crea.

## 5. Lo que se publica en `/health`

```json
"cell_health": {
  "cpu_load": 0.90,
  "ram_free_pct": 0.20,
  "vram_free_pct": null,
  "temperature_c": null,
  "uptime_s": 60,
  "health_score": 0.10,
  "factor_de_calidad": 0.10,
  "factor_de_latencia": 10.0,
  "critica": false,
  "motivo": "cpu saturada"
}
```

Se publica el **score crudo** y no sólo el factor, para que un operador vea el dato antes del suelo. Y
`vram_free_pct` sale como `null`, no como `0.0`: un cero fingiría una VRAM agotada que nadie midió.

## 6. Lo que estos números no dicen

1. **La salud no es la probabilidad real de servir.** Es una **declaración** construida con umbrales
   elegidos (85 °C, 95 °C, 90 % de CPU) que no se calibraron contra fallos observados. Una calibración
   de verdad exigiría registrar cada petición con su salud y su resultado, y eso no está hecho.
2. **Los umbrales térmicos son genéricos.** 85 °C/95 °C sale de lo que hacen los SoC y GPU modernos;
   un chip concreto puede tener otro punto de *throttling*. Se declaran como constantes para que se
   puedan cambiar con razón.
3. **No se midió con carga real.** Los 25 tests comprueban la aritmética, no el comportamiento del
   sistema con la CPU al 95 %. Un experimento así exige saturar la máquina a propósito y medir si el
   enrutado cambia, y eso queda para el prompt 48.
4. **La VRAM nunca se mide en este equipo**, porque `HostMetrics` no la trae y añadir un lector de VRAM
   por plataforma es otro ticket. En esta máquina hay una GPU Intel Arc con 32 GB, pero WMI reporta 2
   GB por el desbordamiento del `uint32` de `AdapterRAM`, así que leerla mal sería peor que no leerla.

## 7. Lo que este ticket deja abierto

- **La salud no viaja por gossip.** Un nodo no sabe si su vecino está al 95 °C. Es el hueco más grande:
  el ticket lo pedía y no se hizo porque exige un campo nuevo en el contrato de `GossipPayload`, y eso
  rompe compatibilidad con los nodos ya desplegados.
- **La lectura de VRAM y temperatura es de la plataforma.** Sin un lector por SO, `vram_free_pct` y
  `temperature_c` quedan siempre en `None` y el score sólo usa CPU y RAM.
- **No hay recalibración.** Los umbrales son constantes. Un sistema en producción debería ajustarlos
  con los fallos que observa, y hoy nadie lo hace.
- **El test del «3×» del ticket es un 2×**, y está escrito así a propósito. Cambiar la fórmula para
  llegar al 3× habría sido adaptar la física al enunciado.
