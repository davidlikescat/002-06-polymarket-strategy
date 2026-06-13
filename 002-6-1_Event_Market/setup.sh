#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SCANNER_PLIST_SRC="$SCRIPT_DIR/launchd/com.polybot.scanner.plist"
SCANNER_PLIST_DST="$HOME/Library/LaunchAgents/com.polybot.scanner.plist"
MONITOR_PLIST_SRC="$SCRIPT_DIR/launchd/com.polybot.monitor.plist"
MONITOR_PLIST_DST="$HOME/Library/LaunchAgents/com.polybot.monitor.plist"

echo "=== Polymarket Bot Setup ==="
echo "Project dir: $SCRIPT_DIR"

# 1. Check Python version
echo "[1/7] Checking Python..."
python3 --version

# 2. Create venv if not exists
if [ ! -d "$SCRIPT_DIR/.venv" ]; then
    echo "[2/7] Creating virtual environment..."
    python3 -m venv "$SCRIPT_DIR/.venv"
else
    echo "[2/7] Virtual environment exists"
fi

# 3. Install dependencies
echo "[3/7] Installing dependencies..."
"$SCRIPT_DIR/.venv/bin/pip" install -r "$SCRIPT_DIR/requirements.txt"

# 4. Create directories
echo "[4/7] Creating directories..."
mkdir -p "$SCRIPT_DIR/data" "$SCRIPT_DIR/logs"

# 5. Check .env
if [ ! -f "$SCRIPT_DIR/.env" ]; then
    cp "$SCRIPT_DIR/.env.example" "$SCRIPT_DIR/.env"
    echo "[5/7] Created .env from template - EDIT THIS FILE!"
    echo "  → $SCRIPT_DIR/.env"
else
    echo "[5/7] .env already exists"
fi

# 6. Configure launchd plists with actual paths
echo "[6/7] Configuring launchd..."
sed "s|REPLACE_WITH_ABSOLUTE_PATH|$SCRIPT_DIR|g" "$SCANNER_PLIST_SRC" > "$SCANNER_PLIST_DST"
echo "  → Scanner plist: $SCANNER_PLIST_DST (30min)"
sed "s|REPLACE_WITH_ABSOLUTE_PATH|$SCRIPT_DIR|g" "$MONITOR_PLIST_SRC" > "$MONITOR_PLIST_DST"
echo "  → Monitor plist: $MONITOR_PLIST_DST (1min)"

# 7. Init DB
echo "[7/7] Initializing database..."
"$SCRIPT_DIR/.venv/bin/python3" "$SCRIPT_DIR/src/scanner.py" --init

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "  1. Edit .env with your keys:"
echo "     nano $SCRIPT_DIR/.env"
echo "  2. Test dry-run:"
echo "     $SCRIPT_DIR/.venv/bin/python3 $SCRIPT_DIR/src/scanner.py --dry-run"
echo "  3. Test monitor:"
echo "     $SCRIPT_DIR/.venv/bin/python3 $SCRIPT_DIR/src/scanner.py --monitor"
echo "  4. Start bot (both scanner + monitor):"
echo "     launchctl load $SCANNER_PLIST_DST"
echo "     launchctl load $MONITOR_PLIST_DST"
echo "  5. Stop bot:"
echo "     launchctl unload $SCANNER_PLIST_DST"
echo "     launchctl unload $MONITOR_PLIST_DST"
echo "  6. View logs:"
echo "     tail -f $SCRIPT_DIR/logs/scanner.log"
