#!/bin/bash

# Load environment variables from .env file if it exists
[ -f .env ] && export $(grep -v '^#' .env | xargs)

# Logging function with timestamps
log() {
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"
}

# Shared timing runner for any background service
run_with_timing() {
  local name="$1"
  shift
  local start_time end_time pid

  log "Starting $name..."
  start_time=$(date +%s)

  "$@" &
  pid=$!
  PIDS+=($pid)

  end_time=$(date +%s)
  log "$name launched in $((end_time - start_time)) seconds (PID=$pid)"
}

# Check required commands
command -v gunicorn >/dev/null 2>&1 || { log "Gunicorn is not installed. Aborting."; exit 1; }
command -v celery >/dev/null 2>&1 || { log "Celery is not installed. Aborting."; exit 1; }

# Set default values
API_WORKERS=${API_WORKERS:-2}
CELERY_WORKERS=${CELERY_WORKERS:-1}
DEPLOYMENT=${DEPLOYMENT:-fastapi,celerybeat,celery,celeryflower}
LOG_LEVEL=${LOG_LEVEL:-INFO}

IFS=',' read -ra SERVICES <<< "$DEPLOYMENT"
log "Starting deployment with services: $DEPLOYMENT"

seen=()
PIDS=()

for service in "${SERVICES[@]}"; do
  if [[ " ${seen[*]} " == *" $service "* ]]; then
    log "Duplicate service '$service' detected. Skipping."
    continue
  fi
  seen+=("$service")

  case "$service" in
    fastapi)
      run_with_timing "FastAPI with $API_WORKERS workers" \
        gunicorn -k uvicorn.workers.UvicornWorker -w "$API_WORKERS" --timeout 60 --graceful-timeout 30 -b 0.0.0.0:8000 app.main:app
      ;;

    celery)
      run_with_timing "Celery worker with $CELERY_WORKERS workers" \
        celery -A app.celeryapp.main worker -c "$CELERY_WORKERS" --loglevel="$LOG_LEVEL"
      ;;

    celerybeat)
      run_with_timing "Celery Beat" \
        celery -A app.celeryapp.main beat --loglevel="$LOG_LEVEL"
      ;;

    celeryflower)
      AUTH_OPTION=""
      if [[ -n "$CELERY_FLOWER_BASIC_AUTH" ]]; then
        AUTH_OPTION="--basic_auth=$CELERY_FLOWER_BASIC_AUTH"
      fi
      run_with_timing "Celery Flower" \
        celery -A app.celeryapp.main flower $AUTH_OPTION --loglevel="$LOG_LEVEL" --port=5555
      ;;

    *)
      log "Unknown service: $service. Skipping."
      ;;
  esac
done

# Wait for all started background services
for pid in "${PIDS[@]}"; do
  wait "$pid"
done
