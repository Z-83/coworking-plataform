#!/usr/bin/env bash
set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GAME_DAY="$PROJECT_ROOT/chaos/experiments/game-day.sh"
TEMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TEMP_DIR"' EXIT

mkdir -p "$TEMP_DIR/bin"
cat > "$TEMP_DIR/bin/curl" <<'STUB'
#!/usr/bin/env bash
case "$*" in
    *"/health"*) printf '{"status":"ok"}' ;;
    *"/metrics"*) printf 'orders_requests_total 1\n' ;;
    *"/orders"*) printf '404' ;;
    *) exit 1 ;;
esac
STUB
cat > "$TEMP_DIR/bin/aws" <<'STUB'
#!/usr/bin/env bash
printf 'called\n' >> "$AWS_MARKER"
STUB
chmod +x "$TEMP_DIR/bin/curl" "$TEMP_DIR/bin/aws"

OUTPUT="$TEMP_DIR/output.txt"
REPORT="$TEMP_DIR/report.txt"
PATH="$TEMP_DIR/bin:$PATH" \
AWS_MARKER="$TEMP_DIR/aws-calls.txt" \
REPORT_FILE="$REPORT" \
API_URL="http://localhost:8004" \
MESSAGES=2 \
DRY_RUN=true \
bash "$GAME_DAY" > "$OUTPUT"

for scenario in "1/5 RDS" "2/5 Lambda" "3/5 Contrato API" "4/5 SQS" "5/5 OpenAI"; do
    grep -q "$scenario" "$OUTPUT"
done
grep -q "HTTP 404" "$OUTPUT"
grep -q "acciones AWS ejecutadas: 0" "$OUTPUT"
grep -q "RESULTADO: 5/5" "$REPORT"
[[ ! -e "$TEMP_DIR/aws-calls.txt" ]]

if PATH="$TEMP_DIR/bin:$PATH" \
    AWS_MARKER="$TEMP_DIR/aws-calls.txt" \
    DRY_RUN=false \
    CHAOS_APPROVED=YES \
    bash "$GAME_DAY" > "$TEMP_DIR/live-output.txt" 2>&1; then
    echo "ERROR: DRY_RUN=false debio ser rechazado." >&2
    exit 1
fi
grep -q "solo ejecuta simulaciones locales seguras" "$TEMP_DIR/live-output.txt"
[[ ! -e "$TEMP_DIR/aws-calls.txt" ]]

echo "OK: cinco escenarios, prueba API y bloqueo de acciones AWS verificados."
