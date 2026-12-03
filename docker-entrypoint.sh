#!/bin/sh
# Serve a mounted repository when /workspace has content; otherwise fall
# back to the bundled CodeLens source so `docker run` works out of the box.
set -e
PORT="${CODELENS_PORT:-8000}"
if [ -d /workspace ] && [ -n "$(ls -A /workspace 2>/dev/null)" ]; then
  export CODELENS_ALLOWED_ROOT=/workspace
  exec codelens serve /workspace --host 0.0.0.0 --port "$PORT"
fi
export CODELENS_ALLOWED_ROOT=/app
exec codelens serve /app --host 0.0.0.0 --port "$PORT"
