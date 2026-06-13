#!/bin/bash
# PolyBot — Stop all services
echo "=== PolyBot Stop ==="

SCANNER_PLIST="$HOME/Library/LaunchAgents/com.polybot.scanner.plist"
MONITOR_PLIST="$HOME/Library/LaunchAgents/com.polybot.monitor.plist"

# Stop launchd services
launchctl unload "$SCANNER_PLIST" 2>/dev/null && echo "[Scanner] Stopped" || echo "[Scanner] Not running"
launchctl unload "$MONITOR_PLIST" 2>/dev/null && echo "[Monitor] Stopped" || echo "[Monitor] Not running"

# Stop dashboard
pkill -f "dashboard.py" 2>/dev/null && echo "[Dashboard] Stopped" || echo "[Dashboard] Not running"
echo "Done."
