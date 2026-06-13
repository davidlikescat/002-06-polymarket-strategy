#!/bin/bash
# CopyBot — Start all services via launchd
cd "$(dirname "$0")"

echo "=== CopyBot Start ==="

# Check wallets
WALLET_COUNT=$(.venv/bin/python3 -c "import json; print(len(json.load(open('config/wallets.json')).get('wallets',[])))" 2>/dev/null)
if [ "$WALLET_COUNT" = "0" ] || [ -z "$WALLET_COUNT" ]; then
    echo ""
    echo "[WARNING] No wallets registered!"
    echo "  Run first:  .venv/bin/python3 scan_wallets.py"
    echo ""
    exit 1
fi
echo "[Wallets] $WALLET_COUNT wallets tracked"

# Symlink plists to LaunchAgents
LAUNCH_DIR="$HOME/Library/LaunchAgents"
mkdir -p "$LAUNCH_DIR"

for plist in launchd/com.copybot.*.plist; do
    name=$(basename "$plist")
    cp "$plist" "$LAUNCH_DIR/$name"
done

# Load services
for svc in monitor dashboard scanner; do
    LABEL="com.copybot.$svc"
    if launchctl list | grep -q "$LABEL"; then
        echo "[$svc] Already running"
    else
        echo "[$svc] Starting..."
        launchctl load "$LAUNCH_DIR/$LABEL.plist" 2>/dev/null || echo "[$svc] Failed to load"
    fi
done

echo ""
echo "Dashboard:  http://localhost:5001"
echo "Logs:       tail -f logs/copy_bot.log"
echo "Stop all:   ./stop.sh"
