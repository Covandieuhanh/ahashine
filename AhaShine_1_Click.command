#!/bin/zsh
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

PORT="${PORT:-8000}"
URL="http://localhost:${PORT}"
HEALTH_URL="${URL}/health"
LOG_FILE="${SCRIPT_DIR}/backups/ahashine_server.log"
NO_OPEN="${AHA_NO_OPEN:-0}"

LISTENER_ROW="$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN | awk 'NR==2 {print $1" "$2}')"
if [[ -n "${LISTENER_ROW}" ]]; then
  LISTENER_CMD="${LISTENER_ROW%% *}"
  LISTENER_PID="${LISTENER_ROW##* }"
  case "${LISTENER_CMD}" in
    Python|python|python3)
      echo "Found running Python on port ${PORT} (PID ${LISTENER_PID}). Restarting to load latest updates..."
      kill "${LISTENER_PID}" >/dev/null 2>&1 || true
      sleep 1
      if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
        kill -9 "${LISTENER_PID}" >/dev/null 2>&1 || true
      fi
      ;;
    *)
      echo "Port ${PORT} is being used by ${LISTENER_CMD} (PID ${LISTENER_PID})."
      echo "Please close that app or run: PORT=8010 ./AhaShine_1_Click.command"
      read -r "?Press Enter to close..."
      exit 1
      ;;
  esac
fi

if [[ -x "${SCRIPT_DIR}/.venv/bin/python3" ]]; then
  PYTHON_BIN="${SCRIPT_DIR}/.venv/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
else
  echo "python3 was not found."
  echo "Install Python 3 from https://www.python.org/downloads/macos/"
  read -r "?Press Enter to close..."
  exit 1
fi

mkdir -p "${SCRIPT_DIR}/backups"

echo "Starting AhaShine server..."
"$PYTHON_BIN" "${SCRIPT_DIR}/server.py" >"${LOG_FILE}" 2>&1 &
SERVER_PID=$!

cleanup() {
  if kill -0 "$SERVER_PID" >/dev/null 2>&1; then
    kill "$SERVER_PID" >/dev/null 2>&1
  fi
}
trap cleanup EXIT INT TERM

READY=0
for _ in {1..40}; do
  if curl -fsS "$HEALTH_URL" >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 0.25
done

if [[ "$READY" -eq 1 ]]; then
  if [[ "$NO_OPEN" != "1" ]]; then
    open "$URL"
  fi
  echo "AhaShine is open at ${URL}"
  echo "Keep this Terminal window open while using the app."
  echo "Press Ctrl + C to stop."
else
  echo "Server did not start correctly."
  echo "Check log: ${LOG_FILE}"
  exit 1
fi

wait "$SERVER_PID"
