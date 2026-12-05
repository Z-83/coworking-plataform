# coworking-platform - Observabilidad (LAB 15, 16 y 17 + Game Day)

Servicio de reservas de coworking (`orders-service`, FastAPI + PostgreSQL) con:

- **Trazas** con OpenTelemetry -> Jaeger  (`orders-service/telemetry.py`)
- **Metricas** con Prometheus Client -> Prometheus -> Grafana  (`orders-service/metrics.py`)
- **Stack local** con Docker Compose  (`docker-compose-observability.yml`)
- **Chaos / Game Day** (`chaos/experiments/game-day.sh`, simulacion local segura)

## 1. Levantar todo (Docker Desktop abierto)

Si el puerto `8002` ya esta ocupado, selecciona otro puerto antes de levantar el stack:

```powershell
$env:ORDERS_PORT = "8004"
docker compose -f docker-compose-observability.yml up -d --build
```

Sin esa variable, la API se publica en `8002`.

```powershell
docker compose -f docker-compose-observability.yml up -d --build
docker compose -f docker-compose-observability.yml ps
```

## 2. Generar trafico

Usa el mismo puerto que elegiste para `ORDERS_PORT`:

```powershell
# Puerto predeterminado:
.\tests\generar-trafico.ps1 -Base http://localhost:8002 -Veces 40

# Si configuraste ORDERS_PORT en 8004:
.\tests\generar-trafico.ps1 -Base http://localhost:8004 -Veces 40
```

## 3. Interfaces

| Servicio | URL | Que mirar |
|---|---|---|
| orders-service | http://localhost:8002/metrics | metricas en texto |
| Prometheus | http://localhost:9090/targets | los 2 objetivos en **UP** |
| Jaeger | http://localhost:16686 | servicio `orders-service` -> Find Traces |
| Grafana | http://localhost:3000 (admin / admin) | Dashboards -> carpeta **Coworking** |

Grafana carga sola el datasource de Prometheus, el de Jaeger y el dashboard
"Coworking - orders-service" (carpeta `observability/`).
Si configuraste `ORDERS_PORT`, sustituye `8002` por ese puerto en las URLs.

## 4. Detener

```powershell
docker compose -f docker-compose-observability.yml down
```

## Game Day local seguro

Desde Git Bash, con el stack de Docker Compose encendido:

```bash
export DRY_RUN=true
export ORDERS_PORT=8004
export API_URL=http://localhost:8004
bash ./chaos/experiments/game-day.sh
bash ./tests/test_game_day.sh
```

El Game Day informa los cinco escenarios, valida la salud, el contrato negativo y las metricas de la API local, y guarda el resultado en `chaos/reports/game-day-latest.txt`. No reinicia RDS, no cambia Lambda, no despliega SAM, no envia mensajes a SQS ni llama a OpenAI. `DRY_RUN=false` se rechaza intencionalmente. Un ejercicio real de AWS necesita una infraestructura de laboratorio y un procedimiento aprobado por separado.

## Repositorio Git

El proyecto se inicializa como repositorio local en la rama `main`. No se publica automaticamente en GitHub. Si ya creaste un repositorio remoto, conectalo y sube la rama:

```bash
git remote add origin <URL_DEL_REPOSITORIO>
git push -u origin main
```

## Estructura

```
coworking-platform/
  README.md
  docker-compose-observability.yml
  orders-service/   (app/main.py, telemetry.py, metrics.py, Dockerfile, requirements.txt)
  observability/    (prometheus.yml, alerts.yml, grafana-provisioning/, grafana-dashboards/)
  chaos/            (experiments/game-day.sh, runbooks/, reports/)
  tests/            (generar-trafico.ps1)
  docs/             (runbook.md, capturas/)
```
