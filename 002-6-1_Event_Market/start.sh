#!/bin/bash
# PolyBot — Start all services
cd "$(dirname "$0")"

echo "=== PolyBot Start ==="

SCANNER_PLIST="$HOME/Library/LaunchAgents/com.polybot.scanner.plist"
MONITOR_PLIST="$HOME/Library/LaunchAgents/com.polybot.monitor.plist"

# Start scanner (30-min AI opportunity scan)
if launchctl list | grep -q com.polybot.scanner; then
    echo "[Scanner] Already running"
else
    echo "[Scanner] Starting (30-min interval)..."
    launchctl load "$SCANNER_PLIST" 2>/dev/null || echo "[Scanner] Failed to load plist"
fi

# Start monitor (1-min position price check)
if launchctl list | grep -q com.polybot.monitor; then
    echo "[Monitor] Already running"
else
    echo "[Monitor] Starting (1-min interval)..."
    launchctl load "$MONITOR_PLIST" 2>/dev/null || echo "[Monitor] Failed to load plist"
fi

# Start dashboard
if pgrep -f "dashboard.py" > /dev/null; then
    echo "[Dashboard] Already running"
else
    echo "[Dashboard] Starting..."
    nohup python src/dashboard.py > /dev/null 2>&1 &
    echo "[Dashboard] PID: $!"
fi

echo ""
echo "Dashboard: http://localhost:5050"
echo "Stop all:  ./stop.sh"
