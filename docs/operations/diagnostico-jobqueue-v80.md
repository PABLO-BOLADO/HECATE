# Diagnóstico · el tejido es un *job queue*, y eso explica todo lo medido

- **Fecha:** 2026-11-07
- **Ticket:** T8
- **Reglas:** R77, R82 · relacionado con [ADR 0108](../../adr/0108-cell-communication.md)

## 1 · El flujo actual, dibujado

```mermaid
sequenceDiagram
    participant C as Cliente
    participant I as ingress.rs
    participant R as PeerReliability
    participant A as Célula A
    C->>I: petición
    I->>R: calidad_ajustada_de(peer) para los 6 pares
    R-->>I: mu − λσ de cada uno
    I->>A: reenvía la petición COMPLETA a la mejor
    A-->>I: respuesta
    I-->>C: respuesta de A
```

**Cinco pasos. Ninguno consulta a una segunda célula. Ninguno compara respuestas. Ninguno pide
revisión.**

## 2 · La comparación con lo que R77 pide

| capa de R77 | ¿aparece en el diagrama? |
| --- | --- |
| state sync | **no**: `PeerReliability` guarda histórico, no estado vivo |
| hypothesis broadcast | **no** |
| shared KV | **no**: cada célula hace su propio prefill |
| consensus loop | **no** |
| self-correction | **no** |

**Cero de cinco.** El diagrama de lo que debería ser:

```mermaid
sequenceDiagram
    participant C as Cliente
    participant B as CellBus
    participant A as Célula A
    participant D as Célula B
    participant E as Célula C
    C->>B: petición
    par exploración paralela
        B->>A: paso 1
        B->>D: paso 1 (hipótesis alternativa)
    end
    A-->>B: respuesta + estado + confianza
    D-->>B: respuesta + estado + confianza
    B->>B: consenso pondera y elige / re-evalúa
    B->>E: revisa la respuesta elegida (self-correction)
    E-->>B: veredicto
    B->>B: decide la final
    B-->>C: respuesta del tejido
```

**La diferencia entre los dos diagramas es el objeto de esta ronda.**

## 3 · Por qué eso explica las tres cifras de la ronda 79

| cifra medida | explicación bajo el diagnóstico |
| --- | --- |
| capacidad 3/50 y 1/59, control negativo empata | el «tejido» era **una composición de dos respuestas**, no una coordinación: el barajado produce lo mismo porque no hay información nueva que el barajado pueda destruir |
| potencia 0,844 y aun así no reproduce | no era falta de tamaño: era que **no había efecto que detectar** con ese arnés |
| coherencia 1/6 | consecuencia directa del diagrama: un conmutador usa un camino |

## 4 · La consecuencia que R82 hace explícita

Si el tejido no coordina, **no puede manifestar la parte de su superioridad que viene de coordinar**.
Eso no es un fallo de la premisa; es un fallo de implementación **localizado y con nombre**:

| cuello | dónde está | qué lo cierra |
| --- | --- | --- |
| coordinación | `ingress.rs`, 5 pasos sin segunda consulta | capas 1–5 → [ADR 0108](../../adr/0108-cell-communication.md) |
| aprovechamiento | pool de 6, uso de 1 | capa 4 (consenso obliga a consultar ≥2) |
| juez | umbral 0,70 con ventana de 0,05 | ejes que no dependen del umbral ([`auditoria-juez-v80.md`](auditoria-juez-v80.md)) |

**Los tres son ingeniería. Ninguno es premisa.** Y los tres se atacan: dos en esta ronda (coordinación
y aprovechamiento) y uno se documenta como cuello con plan.

## 5 · Lo que este diagnóstico **no** dice

No dice que el router esté mal. Un router es la pieza correcta para repartir carga; el error fue
**llamarlo tejido** y medirlo como si coordinara. La ronda 79 midió un router honestamente y encontró
que un router no supera a su mejor célula — lo cual es **exactamente lo que la teoría predice**: un
conmutador no puede superar al mejor de sus destinos.
