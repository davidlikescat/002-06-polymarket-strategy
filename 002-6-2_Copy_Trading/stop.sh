#!/bin/bash
# CopyBot — Stop all services
echo "=== CopyBot Stop ==="

LAUNCH_DIR="$HOME/Library/LaunchAgents"

for svc in monitor dashboard scanner; do
    LABEL="com.copybot.$svc"
    PLIST="$LAUNCH_DIR/$LABEL.plist"
    if launchctl list | grep -q "$LABEL"; then
        launchctl unload "$PLIST" 2>/dev/null && echo "[$svc] Stopped" || echo "[$svc] Failed to stop"
    else
        echo "[$svc] Not running"
    fi
done

echo "Done."
