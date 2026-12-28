#!/usr/bin/env bash

set -Eeuo pipefail

export DISPLAY="${DISPLAY:-:99}"
export HOME="${HOME:-/home/ubuntu}"

export BLENDER_PORT="${BLENDER_PORT:-9876}"
export BLENDER_HOST="${BLENDER_HOST:-127.0.0.1}"
BLENDER_BIN="${BLENDER_BIN:-blender-4.5}"
RESOLUTION="${RESOLUTION:-1280x720x24}"

# uv's installed tools and Python are read-only under /opt.
# Runtime cache belongs in the writable cache tmpfs.
export UV_CACHE_DIR="${HOME}/.cache/uv"

BLENDER_PID=""
XVFB_PID=""
OPENCODE_PID=""

# shellcheck disable=SC2329  # called from trap-invoked cleanup()
stop_process() {
    local pid="$1"

    if [[ -n "${pid}" ]] && kill -0 "${pid}" 2>/dev/null; then
        kill -TERM "${pid}" 2>/dev/null || true
        wait "${pid}" 2>/dev/null || true
    fi
}

# shellcheck disable=SC2329  # invoked via the EXIT trap below
cleanup() {
    trap - EXIT

    echo "[Sandbox] Shutting down..."

    # Stop OpenCode before its Blender MCP backend.
    stop_process "${OPENCODE_PID}"
    stop_process "${BLENDER_PID}"
    stop_process "${XVFB_PID}"

    echo "[Sandbox] Shutdown complete."
}

trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT

echo "=========================================="
echo " OpenCode + Blender Sandbox"
echo "=========================================="

# ------------------------------------------
# Runtime directories
# ------------------------------------------

mkdir -p \
    "${HOME}/.config/opencode" \
    "${HOME}/.local/share/opencode" \
    "${HOME}/.local/state/opencode" \
    "${UV_CACHE_DIR}"

# OpenCode configuration is rebuilt on every start by merge_config.py
# (the image ENTRYPOINT). Do not copy a static default config here.

# ------------------------------------------
# NVIDIA diagnostics
# ------------------------------------------

echo "[GPU] Checking NVIDIA availability..."

if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi || echo "[GPU] nvidia-smi failed"
else
    echo "[GPU] nvidia-smi unavailable"
fi

# ------------------------------------------
# Xvfb
# ------------------------------------------

DISPLAY_NUMBER="${DISPLAY#:}"
DISPLAY_NUMBER="${DISPLAY_NUMBER%%.*}"

# Remove stale lock and socket left behind by a previous X server.
rm -f "/tmp/.X${DISPLAY_NUMBER}-lock" "/tmp/.X11-unix/X${DISPLAY_NUMBER}"

echo "[Xvfb] Starting virtual display..."

Xvfb "${DISPLAY}" \
    -screen 0 "${RESOLUTION}" \
    -ac \
    -nolisten tcp \
    -noreset &

XVFB_PID=$!

for _attempt in $(seq 1 30); do
    if [[ -S "/tmp/.X11-unix/X${DISPLAY_NUMBER}" ]]; then
        break
    fi

    if ! kill -0 "${XVFB_PID}" 2>/dev/null; then
        echo "[Xvfb] Process exited unexpectedly"
        exit 1
    fi

    sleep 1
done

if [[ ! -S "/tmp/.X11-unix/X${DISPLAY_NUMBER}" ]]; then
    echo "[Xvfb] Display startup timed out"
    exit 1
fi

echo "[Xvfb] Display ready: ${DISPLAY}"

# ------------------------------------------
# Blender
# ------------------------------------------

if ! command -v "${BLENDER_BIN}" >/dev/null 2>&1; then
    echo "[Blender] ERROR: Blender executable not found: ${BLENDER_BIN}"
    exit 1
fi

echo "[Blender] Starting Blender..."
echo "[Blender] Executable: ${BLENDER_BIN}"

"${BLENDER_BIN}" \
    --factory-startup \
    --python /opt/scripts/init_blender.py \
    > /tmp/blender.log 2>&1 &

BLENDER_PID=$!

# ------------------------------------------
# Wait for MCP socket
# ------------------------------------------

echo "[MCP] Waiting for Blender socket..."

MCP_READY=0

for _attempt in $(seq 1 60); do
    if ! kill -0 "${BLENDER_PID}" 2>/dev/null; then
        echo "[Blender] Blender exited unexpectedly"
        cat /tmp/blender.log
        exit 1
    fi

    if python3 -c '
import os
import socket

with socket.create_connection(
    (os.environ["BLENDER_HOST"], int(os.environ["BLENDER_PORT"])),
    timeout=1,
):
    pass
' 2>/dev/null; then
        MCP_READY=1
        break
    fi

    sleep 1
done

if [[ "${MCP_READY}" -ne 1 ]]; then
    echo "[MCP] Socket startup timed out"
    cat /tmp/blender.log
    exit 1
fi

echo "[MCP] Blender socket is ready."

# ------------------------------------------
# OpenCode
# ------------------------------------------

echo "=========================================="
echo " Starting OpenCode"
echo " Workspace: /workspace"
echo " Blender: ${BLENDER_HOST}:${BLENDER_PORT}"
echo "=========================================="

cd /workspace

opencode serve \
    --hostname 0.0.0.0 \
    --port 4096 &

OPENCODE_PID=$!

# Keep this shell alive so its EXIT trap can clean up
# Blender and Xvfb when any supervised child exits.
# Any child exit (including a clean exit 0) is non-zero here.

set +e
wait -n "${OPENCODE_PID}" "${BLENDER_PID}" "${XVFB_PID}"
WAIT_STATUS=$?
set -e

if [[ "${WAIT_STATUS}" -eq 0 ]]; then
    exit 1
fi

exit "${WAIT_STATUS}"
