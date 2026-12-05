#!/usr/bin/env bash
set -Eeuo pipefail

DRY_RUN="${DRY_RUN:-true}"
MESSAGES="${MESSAGES:-10}"
ORDERS_PORT="${ORDERS_PORT:-8002}"
API_URL="${API_URL:-http://localhost:${ORDERS_PORT}}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
REPORT_FILE="${REPORT_FILE:-$PROJECT_ROOT/chaos/reports/game-day-latest.txt}"
RESPONSE_FILE="$(mktemp)"
trap 'rm -f "$RESPONSE_FILE"' EXIT

if [[ "$DRY_RUN" != "true" ]]; then
    echo "ERROR: Este Game Day solo ejecuta simulaciones locales seguras."
    echo "No se ejecutaron acciones de AWS. Para un ejercicio AWS real se necesita"
    echo "infraestructura de laboratorio y un procedimiento aprobado por separado."
    exit 2
fi

if [[ ! "$MESSAGES" =~ ^[1-9][0-9]*$ ]] || ((MESSAGES > 10)); then
    echo "ERROR: MESSAGES debe ser un entero entre 1 y 10."
    exit 2
fi

mkdir -p "$(dirname "$REPORT_FILE")"
{
    echo "GAME DAY - INFORME DE SIMULACION"
    echo "Fecha: $(date '+%Y-%m-%d %H:%M:%S %z')"
    echo "Modo: DRY_RUN=true (sin llamadas ni cambios en AWS)"
    echo "API local: $API_URL"
    echo ""
} > "$REPORT_FILE"

record() {
    printf '%s\n' "$1" | tee -a "$REPORT_FILE"
}

echo "======================================"
echo "   GAME DAY: SIMULACION LOCAL SEGURA"
echo "======================================"
echo ""

record "1/5 RDS: SIMULADO. No se reinicio ninguna base de datos."
record "    Observar: disponibilidad de /health, metricas de PostgreSQL y trazas."
record "2/5 Lambda: SIMULADO. No se cambio la concurrencia ni se invoco AWS."
record "    Observar: throttles y errores en el dashboard/CloudWatch del laboratorio."
record "3/5 Contrato API: SIMULADO. No se ejecuto SAM ni se desplego un cambio."
record "4/5 SQS: SIMULADO. Se preparan $MESSAGES mensajes de prueba; no se envia ninguno."
record "    Observar: profundidad/antiguedad de cola y alertas en el laboratorio."
record "5/5 OpenAI: SIMULADO. No se envio una solicitud ni se uso una credencial."
record ""

if command -v curl >/dev/null 2>&1; then
    if health_response="$(curl --silent --show-error --max-time 5 "$API_URL/health" 2>/dev/null)" \
        && [[ "$health_response" == *'"status":"ok"'* ]]; then
        record "API local /health: OK."
    else
        record "API local /health: NO DISPONIBLE; se omitieron las comprobaciones HTTP."
    fi

    if http_code="$(curl --silent --output "$RESPONSE_FILE" --write-out '%{http_code}' \
        --max-time 5 --request POST "$API_URL/orders" \
        --header 'Content-Type: application/json' \
        --data '{"space_id":"ESP999","date":"2030-01-01","start_hour":9,"hours":1,"name":"gameday-test"}' \
        2>/dev/null)"; then
        if [[ "$http_code" == "404" ]]; then
            record "Prueba negativa local de API: OK (espacio inexistente respondio HTTP 404)."
        else
            record "Prueba negativa local de API: HTTP $http_code (se esperaba 404)."
        fi
    else
        record "Prueba negativa local de API: OMITIDA (API no disponible)."
    fi

    if metrics_response="$(curl --silent --show-error --max-time 5 "$API_URL/metrics" 2>/dev/null)" \
        && [[ "$metrics_response" == *"orders_requests_total"* ]]; then
        record "Endpoint local /metrics: OK."
    else
        record "Endpoint local /metrics: NO DISPONIBLE."
    fi
else
    record "Comprobaciones HTTP omitidas: curl no esta instalado."
fi

record ""
record "RESULTADO: 5/5 escenarios simulados; acciones AWS ejecutadas: 0."
record "Este informe no representa una prueba real de RDS, Lambda, SAM, SQS u OpenAI."
record "Informe guardado en: $REPORT_FILE"
