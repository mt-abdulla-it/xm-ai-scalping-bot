#!/bin/bash
# ==============================================================================
# Auto-Start Script for XM Global MT5 (AI Scalping Bot)
# Automatically runs on PC boot / user login
# ==============================================================================

# Wait for desktop session and network connectivity to establish
sleep 10

WORKSPACE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 0. Respect temporary pause lockfile (e.g. 1-week pause)
PAUSE_FILE="$WORKSPACE_DIR/.pause_until"
if [ -f "$PAUSE_FILE" ]; then
    PAUSE_UNTIL=$(cat "$PAUSE_FILE" 2>/dev/null || echo 0)
    NOW_TS=$(date +%s)
    if [ "$NOW_TS" -lt "$PAUSE_UNTIL" ] 2>/dev/null; then
        echo "⏸️ Bot paused until $(date -d "@$PAUSE_UNTIL"). Exiting auto_start_mt5.sh."
        exit 0
    else
        rm -f "$PAUSE_FILE"
    fi
fi

# 1. Start XM Global MT5 Terminal
XM_DIR="$HOME/.wine/drive_c/Program Files/XM Global MT5"
TERMINAL_EXE="$XM_DIR/terminal64.exe"
if [ -f "$XM_DIR/terminal64.exe.build6230.bak" ]; then
    CUR_SIZE=$(stat -c%s "$TERMINAL_EXE" 2>/dev/null || echo 0)
    if [ "$CUR_SIZE" != "121825224" ]; then
        cp -f "$XM_DIR/terminal64.exe.build6230.bak" "$TERMINAL_EXE"
    fi
fi
if ! pgrep -f "terminal64.exe" > /dev/null; then
    echo "Starting XM Global MT5..."
    DISPLAY=:0 WINEDEBUG=-all wine "$TERMINAL_EXE" /skipupdate > /dev/null 2>&1 &
else
    echo "XM Global MT5 is already running."
fi

# 2. Start 24/7 Auto-Pilot Guardian Watchdog
if ! pgrep -f "auto_pilot_guardian.sh" > /dev/null; then
    echo "Starting Auto-Pilot Guardian..."
    DISPLAY=:0 /bin/bash "$WORKSPACE_DIR/auto_pilot_guardian.sh" > /dev/null 2>&1 &
fi

# 3. Start Live Web Dashboard (port 5000)
if ! pgrep -f "dashboard/server.py" > /dev/null; then
    echo "Starting Live Web Dashboard..."
    VENV_PY="$WORKSPACE_DIR/.venv/bin/python3"
    if [ -x "$VENV_PY" ]; then
        "$VENV_PY" "$WORKSPACE_DIR/dashboard/server.py" > /dev/null 2>&1 &
    else
        python3 "$WORKSPACE_DIR/dashboard/server.py" > /dev/null 2>&1 &
    fi
fi

