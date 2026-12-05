# Runbook de observabilidad - coworking-platform

| Sintoma | Donde mirar | Que hacer |
|---|---|---|
| Un objetivo aparece DOWN en Prometheus | http://localhost:9090/targets | Revisar `docker compose ps` y los logs del servicio (`docker compose logs orders-service`). Comprobar puerto y ruta `/metrics`. |
| Aumentan los errores 5xx | Grafana: panel "Solicitudes por codigo de estado" | Abrir Jaeger, filtrar por `error=true` y revisar el span que falla. |
| Las solicitudes tardan mas de lo normal | Grafana: "Latencia p95" | En Jaeger abrir una traza lenta y ver que span consume mas tiempo (consulta SQL, etc.). |
| La base de datos no responde | Grafana: "Conexiones PostgreSQL"; `docker compose logs postgres` | Reiniciar `postgres`; el servicio reintenta la conexion al arrancar. |
| No llegan trazas a Jaeger | `docker compose logs orders-service`; variable `OTEL_ENDPOINT` | Debe ser `http://jaeger:4317` dentro de Docker y `http://localhost:4317` fuera. |

## Game Day local seguro

Desde Git Bash, con Docker Compose activo:

```bash
export DRY_RUN=true
export ORDERS_PORT=8004
export API_URL=http://localhost:8004
bash ./chaos/experiments/game-day.sh
bash ./tests/test_game_day.sh
```

El script simula los cinco escenarios y verifica `/health`, una solicitud negativa controlada a `/orders` y `/metrics`. El reporte se escribe en `chaos/reports/game-day-latest.txt`. No realiza operaciones en AWS. No cambies `DRY_RUN` a `false`: ese modo está bloqueado deliberadamente.
