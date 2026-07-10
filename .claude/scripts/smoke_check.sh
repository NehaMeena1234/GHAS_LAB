#!/bin/bash
# smoke_check.sh — Application Smoke Check
#
# Starts the application, waits for it to be ready, hits a health endpoint,
# and reports success/failure.
#
# Usage:
#   bash smoke_check.sh <START_CMD> <SMOKE_URL> <SMOKE_TIMEOUT> <HTTP_TIMEOUT> <SERVICE_NAME>
#
# START_CMD format:
#   - "mvn spring-boot:run" for Maven-based apps
#   - Custom command if specified in config
#
# Exits:
#   0 on success (HTTP 200)
#   1 on failure (non-200 or startup error)

set -e

if [ $# -lt 5 ]; then
  echo "Usage: smoke_check.sh <START_CMD> <SMOKE_URL> <SMOKE_TIMEOUT> <HTTP_TIMEOUT> <SERVICE_NAME>" >&2
  exit 1
fi

START_CMD="$1"
SMOKE_URL="$2"
SMOKE_TIMEOUT="$3"
HTTP_TIMEOUT="$4"
SERVICE_NAME="$5"

SAFE_SVC=$(echo "$SERVICE_NAME" | tr -c '[:alnum:]' '-')
SMOKE_STDOUT="/tmp/${SAFE_SVC}-smoke-stdout.txt"
SMOKE_STDERR="/tmp/${SAFE_SVC}-smoke-stderr.txt"

echo "Starting application with: $START_CMD"
echo "Logs: stdout=$SMOKE_STDOUT stderr=$SMOKE_STDERR"

# Start the application in the background
eval "$START_CMD" > "$SMOKE_STDOUT" 2> "$SMOKE_STDERR" &
APP_PID=$!

echo "App started (PID $APP_PID)... waiting $SMOKE_TIMEOUT seconds"
sleep "$SMOKE_TIMEOUT"

# Check if process is still running
if ! kill -0 "$APP_PID" 2>/dev/null; then
  echo "HEALTH_CHECK_FAILED — process died during startup"
  echo "--- App stdout (last 40 lines) ---"
  tail -40 "$SMOKE_STDOUT"
  echo "--- App stderr (last 20 lines) ---"
  tail -20 "$SMOKE_STDERR"
  exit 1
fi

# Hit the health endpoint
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time "$HTTP_TIMEOUT" "$SMOKE_URL" || echo "000")

# Stop the application
kill "$APP_PID" 2>/dev/null || true
echo "Spring Boot process stopped."

if [ "$HTTP_CODE" = "200" ]; then
  echo "HEALTH_CHECK_PASSED"
  exit 0
else
  echo "HEALTH_CHECK_FAILED — HTTP $HTTP_CODE"
  echo "--- App stdout (last 40 lines) ---"
  tail -40 "$SMOKE_STDOUT"
  echo "--- App stderr (last 20 lines) ---"
  tail -20 "$SMOKE_STDERR"
  exit 1
fi
