# Docker lab: bloqueado (Docker no instalado)

> Ticket 8 del prompt 51.

## Qué se comprobó

```text
docker --version
docker: El término "docker" no se reconoce como nombre de cmdlet...
```

Docker no está instalado. `docker/docker-compose.yml` y `docker/test-failover.sh` existen desde el
prompt 8 y **no se han modificado**: no se toca lo que no se puede probar.

## Qué haría falta

Docker Desktop con backend WSL2, o un host Linux. Después:

```bash
docker compose -f docker/docker-compose.yml up -d
bash docker/test-failover.sh
docker compose -f docker/docker-compose.yml down
```

## Alternativa disponible: `mesh-net-emulator`

`crates/experimental/mesh-net-emulator` simula latencia, pérdida y particiones entre procesos locales.
**No** simula el aislamiento de contenedor, así que un «lab» montado con él sigue siendo loopback.

Se documenta como alternativa y **no** como sustituto: si alguien lee «failover probado en laboratorio»
tiene que poder saber si hubo contenedores o no. Aquí no los hubo.

## Lo que sí está medido sin Docker

`CellFailover` (ticket 6) está probado con 6 tests unitarios y medido sobre el volcado real en
`four_metrics::metrica_2ter_redundancia_con_failover`: quitar `qwen2.5-3b` y reintentar **recupera 27
tareas** que sin failover se perdían. Es una medición sobre respuestas reales, no una simulación de red.
