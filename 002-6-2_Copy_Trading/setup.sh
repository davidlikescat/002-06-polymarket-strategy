#!/bin/bash
# CopyBot — Initial setup
cd "$(dirname "$0")"
PROJ_DIR="$(pwd)"

echo "=== CopyBot Setup ==="

# 1. Create venv
if [ ! -d ".venv" ]; then
    echo "[1/4] Creating virtual environment..."
    python3 -m venv .venv
else
    echo "[1/4] .venv already exists"
fi

source .venv/bin/activate

# 2. Install dependencies
echo "[2/4] Installing dependencies..."
pip install -r requirements.txt -q

# 3. Create directories
echo "[3/4] Creating directories..."
mkdir -p data logs

# 4. Configure launchd plists with actual paths
echo "[4/4] Configuring launchd..."
PYTHON_PATH="$PROJ_DIR/.venv/bin/python3"

for plist in launchd/*.plist; do
    sed -i '' "s|REPLACE_WITH_ABSOLUTE_PATH|$PROJ_DIR|g" "$plist" 2>/dev/null
    sed -i '' "s|REPLACE_PYTHON_PATH|$PYTHON_PATH|g" "$plist" 2>/dev/null
done

echo ""
echo "Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Add wallets:  python3 scan_wallets.py"
echo "  2. Start bot:    ./start.sh"
echo "  3. Dashboard:    http://localhost:5001"
echo "  4. Stop bot:     ./stop.sh"
