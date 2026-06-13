# Scan/Monitor Separation Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Split the single `run_scan()` into two independent processes — 30min AI opportunity scanner and 1min position monitor — to reduce stop-loss reaction time from 15 minutes to 1 minute.

**Architecture:** `scanner.py` gets a new `run_monitor()` function alongside the existing `run_scan()`. CLI argument `--monitor` selects which to run. Two separate launchd plists schedule them independently. SQLite WAL mode handles concurrent access safely.

**Tech Stack:** Python 3.12, SQLite (WAL), launchd, requests, fcntl

---

### Task 1: Add MONITOR_INTERVAL to settings.py

**Files:**
- Modify: `config/settings.py:29`

**Step 1: Add MONITOR_INTERVAL setting**

In `config/settings.py`, after line 29 (`SCAN_INTERVAL = 900`), update SCAN_INTERVAL and add MONITOR_INTERVAL:

```python
SCAN_INTERVAL = 1800  # 30 minutes (AI 기회 스캔 — Claude CLI 비용 고려)
MONITOR_INTERVAL = 60  # 1 minute (포지션 가격 체크 — API 가격만 조회, 가벼움)
```

**Step 2: Verify import works**

Run: `.venv/bin/python3 -c "from config.settings import SCAN_INTERVAL, MONITOR_INTERVAL; print(f'SCAN={SCAN_INTERVAL}, MONITOR={MONITOR_INTERVAL}')"`

Expected: `SCAN=1800, MONITOR=60`

---

### Task 2: Add DB migration for last_monitor_at

**Files:**
- Modify: `src/position_store.py:99-106`

**Step 1: Write the failing test**

Create test in `tests/test_position_store.py`:

```python
def test_bot_state_has_last_monitor_at(tmp_path):
    """bot_state should have last_monitor_at column after migration."""
    from src.position_store import PositionStore
    store = PositionStore(str(tmp_path / "test.db"))
    state = store.get_bot_state()
    assert "last_monitor_at" in state
    store.close()
```

**Step 2: Run test to verify it fails**

Run: `.venv/bin/python3 -m pytest tests/test_position_store.py::test_bot_state_has_last_monitor_at -v`

Expected: FAIL (key not found)

**Step 3: Add migration in position_store.py**

In `_migrate()`, add after the existing confidence migration:

```python
def _migrate(self):
    """Add columns that may not exist in older DB schemas."""
    cursor = self.conn.execute("PRAGMA table_info(positions)")
    columns = {row[1] for row in cursor.fetchall()}
    if "confidence" not in columns:
        self.conn.execute("ALTER TABLE positions ADD COLUMN confidence REAL DEFAULT 0")
        self.conn.commit()

    # Add last_monitor_at to bot_state if missing
    cursor = self.conn.execute("PRAGMA table_info(bot_state)")
    bs_columns = {row[1] for row in cursor.fetchall()}
    if "last_monitor_at" not in bs_columns:
        self.conn.execute("ALTER TABLE bot_state ADD COLUMN last_monitor_at TEXT")
        self.conn.commit()
```

**Step 4: Run test to verify it passes**

Run: `.venv/bin/python3 -m pytest tests/test_position_store.py::test_bot_state_has_last_monitor_at -v`

Expected: PASS

**Step 5: Run all existing position_store tests**

Run: `.venv/bin/python3 -m pytest tests/test_position_store.py -v`

Expected: All PASS

---

### Task 3: Add get_market_by_id helper to PositionStore

**Files:**
- Modify: `src/position_store.py` (add method after `get_cached_markets`)

The monitor needs to look up token_id and end_date for each open position's market. Currently this info is in the `markets` table.

**Step 1: Write the failing test**

Add to `tests/test_position_store.py`:

```python
def test_get_market_by_id(tmp_path):
    """get_market_by_id returns market dict or None."""
    from src.position_store import PositionStore
    store = PositionStore(str(tmp_path / "test.db"))

    # Insert a market
    store.upsert_market(
        market_id="mkt_abc",
        title="Test Market",
        yes_token_id="tok_yes",
        no_token_id="tok_no",
        yes_price=0.60,
        no_price=0.40,
        volume_24h=5000.0,
        end_date="2026-04-01T00:00:00Z",
    )

    # Found
    result = store.get_market_by_id("mkt_abc")
    assert result is not None
    assert result["yes_token_id"] == "tok_yes"
    assert result["no_token_id"] == "tok_no"
    assert result["end_date"] == "2026-04-01T00:00:00Z"

    # Not found
    assert store.get_market_by_id("nonexistent") is None
    store.close()
```

**Step 2: Run test to verify it fails**

Run: `.venv/bin/python3 -m pytest tests/test_position_store.py::test_get_market_by_id -v`

Expected: FAIL (AttributeError: no method)

**Step 3: Implement get_market_by_id**

Add after `get_cached_markets()` in `position_store.py`:

```python
def get_market_by_id(self, market_id: str) -> Optional[dict]:
    """Return a single market dict by market_id, or None if not found."""
    row = self.conn.execute(
        "SELECT * FROM markets WHERE market_id = ?", (market_id,)
    ).fetchone()
    return dict(row) if row else None
```

**Step 4: Run test to verify it passes**

Run: `.venv/bin/python3 -m pytest tests/test_position_store.py::test_get_market_by_id -v`

Expected: PASS

---

### Task 4: Create run_monitor() function in scanner.py

This is the core task. Extract position monitoring logic from `run_scan()` into a new `run_monitor()` function.

**Files:**
- Modify: `src/scanner.py` (add `run_monitor()` after `run_scan()`)

**Step 1: Write run_monitor() function**

Add the following function after `run_scan()` (before `__main__`):

```python
# =========================================================================
# run_monitor  --  1-minute position monitoring cycle
# =========================================================================
def run_monitor() -> None:
    """Check open positions for exit signals and execute sells.

    Lightweight cycle (runs every 1 minute):
    - Fetches current price for each open position only (no full market snapshot)
    - Checks stop-loss, confidence exit, hold-to-settlement
    - Executes sell orders when exit conditions are met
    - Sends Discord alerts on sell events and hourly summaries
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Separate lock file — monitor and scanner can run simultaneously
    lock_path = DB_PATH.parent / "monitor.lock"
    lock_file = open(lock_path, "w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        logger.warning("Another monitor instance is running. Skipping.")
        lock_file.close()
        return

    store = PositionStore(str(DB_PATH))
    collector = MarketDataCollector()
    risk = RiskManager(
        balance=INITIAL_BALANCE,
        max_single_pct=MAX_SINGLE_TRADE_PCT,
        max_single_type_c_pct=MAX_SINGLE_TRADE_TYPE_C_PCT,
        max_open_pct=MAX_OPEN_POSITIONS_PCT,
        daily_limit=DAILY_LOSS_LIMIT_PCT,
        weekly_limit=WEEKLY_LOSS_LIMIT_PCT,
    )
    trader = Trader(
        private_key=POLYGON_PRIVATE_KEY,
        wallet_address=POLYMARKET_WALLET_ADDRESS,
        dry_run=DRY_RUN,
        chain_id=CHAIN_ID,
    )
    discord = DiscordReporter(webhook_url=DISCORD_WEBHOOK_URL)

    try:
        # -- Load state -----------------------------------------------
        state = store.get_bot_state()
        balance = state["balance"]
        daily_pnl = state["daily_pnl"]
        weekly_pnl = state["weekly_pnl"]
        is_halted = bool(state["is_halted"])
        risk.balance = balance

        # Check if halt has expired
        if is_halted and state.get("halt_until"):
            try:
                halt_until_dt = datetime.fromisoformat(state["halt_until"])
                if datetime.now(timezone.utc) >= halt_until_dt:
                    is_halted = False
                    store.update_bot_state(is_halted=0, halt_reason=None, halt_until=None)
                    logger.info("Halt period expired — resuming.")
                else:
                    logger.debug("Trading halted until %s. Monitor skipping.", state["halt_until"])
                    return
            except (ValueError, TypeError):
                pass

        if is_halted:
            logger.debug("Trading halted. Monitor skipping.")
            return

        # -- Check halt triggers (daily/weekly loss limits) -----------
        daily_pnl_pct = daily_pnl / balance if balance else 0.0
        weekly_pnl_pct = weekly_pnl / balance if balance else 0.0

        halt_check = risk.should_halt(daily_pnl_pct, weekly_pnl_pct)
        if halt_check["halt"]:
            logger.warning("HALT triggered by monitor: %s", halt_check["reason"])
            store.update_bot_state(
                is_halted=1,
                halt_reason=halt_check["reason"],
                halt_until=halt_check["halt_until"],
            )
            discord.notify_alert(
                reason=halt_check["reason"],
                daily_pnl=daily_pnl,
                daily_pnl_pct=daily_pnl_pct * 100,
                action=f"Trading halted for {halt_check['duration_hours']}h",
                resume=halt_check["halt_until"],
            )
            return

        # -- Monitor open positions -----------------------------------
        positions = store.get_open_positions()
        if not positions:
            logger.debug("No open positions. Monitor done.")
            store.update_bot_state(last_monitor_at=datetime.now(timezone.utc).isoformat())
            return

        logger.info("Monitoring %d open positions ...", len(positions))

        position_lines = []
        total_unrealized_pnl = 0.0
        closed_count = 0

        for pos in positions:
            pos_id = pos["id"]
            market_id = pos["market_id"]
            entry_price = pos["entry_price"]
            direction = pos.get("direction", "")
            stop_loss = pos["stop_loss"]
            pos_confidence = pos.get("confidence", 0) or 0

            # Look up market info from DB
            market = store.get_market_by_id(market_id)
            if not market:
                logger.debug("  Position #%d: market %s not in DB, skipping.", pos_id, market_id[:8])
                continue

            # Fetch current price via API (lightweight, per-token)
            if pos["type"] == "A":
                yes_price = collector.fetch_price(market["yes_token_id"]) or 0
                no_price = collector.fetch_price(market["no_token_id"]) or 0
                current_price = yes_price + no_price
            elif direction == "BUY_YES":
                current_price = collector.fetch_price(market["yes_token_id"]) or 0
            else:
                current_price = collector.fetch_price(market["no_token_id"]) or 0

            if current_price <= 0:
                logger.debug("  Position #%d: price fetch returned 0, skipping.", pos_id)
                continue

            store.update_position_price(pos_id, current_price)

            hours_left = _hours_to_resolution(market.get("end_date"))

            # Determine exit
            if pos["type"] == "A":
                pnl_pct = (current_price - entry_price) / entry_price if entry_price else 0.0
                close_check = {"close": False, "reason": "hold", "pnl_pct": pnl_pct}
            else:
                close_check = risk.should_close_position(
                    entry_price=entry_price,
                    current_price=current_price,
                    stop_loss=stop_loss,
                    hours_to_resolution=hours_left,
                    confidence=pos_confidence,
                    hold_to_settlement_hours=HOLD_TO_SETTLEMENT_DAYS * 24,
                    confidence_exit_buffer=CONFIDENCE_EXIT_BUFFER,
                    confidence_exit_cap=CONFIDENCE_EXIT_CAP,
                )

            if close_check["close"]:
                pnl_pct = close_check["pnl_pct"]
                pnl_usdc = pnl_pct * pos["size_usdc"]

                logger.info(
                    "  Closing position #%d (%s): reason=%s pnl=%.2f%%",
                    pos_id, pos["type"], close_check["reason"], pnl_pct * 100,
                )

                # Execute sell order
                if pos["type"] == "A":
                    yes_sell = trader.sell(
                        market["yes_token_id"],
                        pos["size_usdc"] / entry_price if entry_price else 0,
                        collector.fetch_price(market["yes_token_id"]) or 0,
                    )
                    no_sell = trader.sell(
                        market["no_token_id"],
                        pos["size_usdc"] / entry_price if entry_price else 0,
                        collector.fetch_price(market["no_token_id"]) or 0,
                    )
                    if yes_sell.get("status") == "error" and no_sell.get("status") == "error":
                        logger.error("  Failed to sell both sides of position #%d", pos_id)
                        continue
                else:
                    if direction == "BUY_YES":
                        sell_token = market["yes_token_id"]
                    else:
                        sell_token = market["no_token_id"]

                    amount = pos["size_usdc"] / entry_price if entry_price else 0
                    sell_result = trader.sell(sell_token, amount, current_price)
                    if sell_result.get("status") == "error":
                        logger.error("  Failed to sell position #%d: %s", pos_id, sell_result.get("error"))
                        continue

                store.close_position(pos_id, close_check["reason"], pnl_usdc)
                closed_count += 1

                # Update P&L
                daily_pnl += pnl_usdc
                weekly_pnl += pnl_usdc
                balance += pnl_usdc
                store.update_bot_state(
                    balance=balance,
                    daily_pnl=daily_pnl,
                    weekly_pnl=weekly_pnl,
                )

                daily_pnl_pct_now = daily_pnl / balance if balance else 0.0
                discord.notify_close(
                    market_title=pos.get("reasoning", market_id)[:60],
                    reason=close_check["reason"],
                    pnl=pnl_usdc,
                    pnl_pct=pnl_pct * 100,
                    daily_pnl=daily_pnl,
                    daily_pnl_pct=daily_pnl_pct_now * 100,
                )
            else:
                pnl_pct = close_check["pnl_pct"]
                pnl_usdc = pnl_pct * pos["size_usdc"]
                total_unrealized_pnl += pnl_usdc
                emoji = "\U0001f7e2" if pnl_pct >= 0 else "\U0001f534"
                title_short = (pos.get("reasoning") or market_id)[:30]
                position_lines.append(
                    f"  {emoji} #{pos_id} {title_short}\n"
                    f"    {pos.get('direction','')} | ${pos['size_usdc']:.2f} | "
                    f"진입 {entry_price:.2f} → 현재 {current_price:.2f} | "
                    f"PnL {pnl_pct*100:+.1f}% (${pnl_usdc:+.2f})"
                )

        # -- Hourly report (only when hour boundary is crossed) -------
        now_utc = datetime.now(timezone.utc)
        last_monitor = state.get("last_monitor_at")
        if last_monitor:
            try:
                last_mon_dt = datetime.fromisoformat(last_monitor)
                if last_mon_dt.hour != now_utc.hour and position_lines:
                    open_positions = store.get_open_positions()
                    open_value = sum(p["size_usdc"] for p in open_positions)
                    discord.notify_hourly(
                        daily_pnl=daily_pnl,
                        daily_pnl_pct=daily_pnl_pct * 100,
                        open_positions=len(open_positions),
                        open_value=open_value,
                        trades_today=0,
                        wins=0,
                        losses=0,
                    )
                    if position_lines:
                        discord.send(
                            f"\U0001f4cb **포지션 현황 ({len(position_lines)}개)**\n"
                            + "\n".join(position_lines)
                        )
                    logger.info("Hourly monitor report sent.")
            except (ValueError, TypeError):
                pass

        store.update_bot_state(last_monitor_at=now_utc.isoformat())

        if closed_count > 0:
            logger.info("Monitor: closed %d position(s).", closed_count)
        else:
            logger.debug("Monitor: all positions holding.")

    except Exception:
        logger.exception("Unhandled error in run_monitor")
    finally:
        store.close()
        fcntl.flock(lock_file, fcntl.LOCK_UN)
        lock_file.close()
```

**Step 2: Verify syntax**

Run: `.venv/bin/python3 -c "import src.scanner; print('OK')"`

Expected: `OK`

---

### Task 5: Remove position monitoring from run_scan()

**Files:**
- Modify: `src/scanner.py` (lines 609-778)

**Step 1: Replace Step 8 monitoring block**

Remove lines 609-745 (the entire "Step 8: Monitor open positions" block) and replace with a simple comment:

```python
        # ==============================================================
        # Step 8: Position monitoring moved to run_monitor() (1-min cycle)
        # ==============================================================
```

**Step 2: Update the scan completion message**

Replace the "스캔 완료" Discord message (around old line 776-778) to reflect the new architecture:

```python
        # ==============================================================
        # Step 10: Hourly / daily reports (keep in scanner for scan-time context)
        # ==============================================================
        now_utc = datetime.now(timezone.utc)
        if last_scan:
            try:
                last_dt = datetime.fromisoformat(last_scan)
                if last_dt.hour != now_utc.hour:
                    open_positions = store.get_open_positions()
                    open_value = sum(p["size_usdc"] for p in open_positions)
                    discord.notify_hourly(
                        daily_pnl=daily_pnl,
                        daily_pnl_pct=daily_pnl_pct * 100,
                        open_positions=len(open_positions),
                        open_value=open_value,
                        trades_today=0,
                        wins=0,
                        losses=0,
                    )
                    logger.info("Hourly report sent.")
            except (ValueError, TypeError):
                pass

        # ==============================================================
        # Step 11: Update last_scan_at
        # ==============================================================
        store.update_bot_state(last_scan_at=now_utc.isoformat())
        discord.send(
            f"\u2705 **스캔 완료** — 다음 AI 스캔: ~30분 후 | 포지션 모니터: 1분 간격 실행 중"
        )
        logger.info("=== Scan complete ===")
```

**Step 3: Verify syntax**

Run: `.venv/bin/python3 -c "import src.scanner; print('OK')"`

Expected: `OK`

---

### Task 6: Update __main__ to support --monitor

**Files:**
- Modify: `src/scanner.py` (lines 792-802)

**Step 1: Update argparse and dispatch**

Replace the `__main__` block:

```python
# =========================================================================
# __main__
# =========================================================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Polymarket Arbitrage Bot Scanner")
    parser.add_argument("--init", action="store_true", help="Initialize DB and test API connection")
    parser.add_argument("--dry-run", action="store_true", help="Run scan (DRY_RUN from .env controls trades)")
    parser.add_argument("--monitor", action="store_true", help="Run position monitor (1-min cycle)")
    args = parser.parse_args()

    if args.init:
        init_db()
    elif args.monitor:
        run_monitor()
    else:
        run_scan()
```

**Step 2: Verify both modes parse**

Run: `.venv/bin/python3 src/scanner.py --help`

Expected output should show `--monitor` option.

---

### Task 7: Create launchd plist for monitor

**Files:**
- Create: `launchd/com.polybot.monitor.plist`

**Step 1: Create the plist file**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.polybot.monitor</string>
    <key>ProgramArguments</key>
    <array>
        <string>REPLACE_WITH_ABSOLUTE_PATH/.venv/bin/python3</string>
        <string>REPLACE_WITH_ABSOLUTE_PATH/src/scanner.py</string>
        <string>--monitor</string>
    </array>
    <key>StartInterval</key>
    <integer>60</integer>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
    <key>WorkingDirectory</key>
    <string>REPLACE_WITH_ABSOLUTE_PATH</string>
    <key>StandardOutPath</key>
    <string>REPLACE_WITH_ABSOLUTE_PATH/logs/monitor_stdout.log</string>
    <key>StandardErrorPath</key>
    <string>REPLACE_WITH_ABSOLUTE_PATH/logs/monitor_stderr.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>POLYBOT_HOME</key>
        <string>REPLACE_WITH_ABSOLUTE_PATH</string>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/Users/hh/.npm-global/bin:REPLACE_WITH_ABSOLUTE_PATH/.venv/bin:/Users/hh/.local/bin</string>
    </dict>
</dict>
</plist>
```

---

### Task 8: Update scanner plist StartInterval

**Files:**
- Modify: `launchd/com.polybot.scanner.plist:13`

**Step 1: Change StartInterval from 1800 to 1800**

The scanner plist currently has `<integer>1800</integer>`. This is already correct for 30-minute intervals. Verify it matches settings.py.

Actually, looking at the current file, it already has `1800`. No change needed here. Confirm and move on.

---

### Task 9: Update setup.sh to install both plists

**Files:**
- Modify: `setup.sh`

**Step 1: Update setup.sh**

Replace the plist installation section (around lines 6-7 and 41-43):

```bash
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
```

---

### Task 10: Update start.sh and stop.sh

**Files:**
- Modify: `start.sh`
- Modify: `stop.sh`

**Step 1: Update start.sh**

```bash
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
```

**Step 2: Update stop.sh**

```bash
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
```

---

### Task 11: Write integration test for run_monitor

**Files:**
- Create: `tests/test_monitor.py`

**Step 1: Write test for monitor with open positions that trigger stop-loss**

```python
"""Tests for run_monitor() — position monitoring and exit execution."""

import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# Ensure project root on path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def test_monitor_stop_loss_triggers_sell(tmp_path):
    """Monitor should sell when price drops below stop-loss."""
    from src.position_store import PositionStore

    db_path = tmp_path / "test.db"
    store = PositionStore(str(db_path))

    # Setup: initial balance
    store.update_bot_state(balance=500.0, daily_pnl=0.0, weekly_pnl=0.0)

    # Insert a market
    store.upsert_market(
        market_id="mkt_btc",
        title="BTC > 100k?",
        yes_token_id="tok_yes_btc",
        no_token_id="tok_no_btc",
        yes_price=0.80,
        no_price=0.20,
        volume_24h=50000,
        end_date="2026-05-01T00:00:00Z",
    )

    # Open a position at 0.80, stop-loss at 0.40 (50% of entry)
    store.open_position(
        market_id="mkt_btc",
        type="C",
        direction="BUY_YES",
        entry_price=0.80,
        size_usdc=25.0,
        size_pct=0.05,
        take_profit=0,
        stop_loss=0.40,
        confidence=85,
        reasoning="BTC will hit 100k",
    )
    store.close()

    # Mock dependencies
    with patch("src.scanner.DB_PATH", db_path), \
         patch("src.scanner.MarketDataCollector") as MockCollector, \
         patch("src.scanner.Trader") as MockTrader, \
         patch("src.scanner.DiscordReporter") as MockDiscord:

        # Price dropped to 0.35 (below stop-loss of 0.40)
        mock_collector = MockCollector.return_value
        mock_collector.fetch_price.return_value = 0.35

        mock_trader = MockTrader.return_value
        mock_trader.sell.return_value = {"status": "executed"}

        mock_discord = MockDiscord.return_value

        from src.scanner import run_monitor
        run_monitor()

        # Verify sell was called
        mock_trader.sell.assert_called_once()

        # Verify position is closed in DB
        store2 = PositionStore(str(db_path))
        open_positions = store2.get_open_positions()
        assert len(open_positions) == 0, "Position should be closed after stop-loss"
        store2.close()


def test_monitor_no_positions_exits_quickly(tmp_path):
    """Monitor should exit quickly when there are no open positions."""
    from src.position_store import PositionStore

    db_path = tmp_path / "test.db"
    store = PositionStore(str(db_path))
    store.update_bot_state(balance=500.0)
    store.close()

    with patch("src.scanner.DB_PATH", db_path), \
         patch("src.scanner.MarketDataCollector"), \
         patch("src.scanner.Trader"), \
         patch("src.scanner.DiscordReporter"):

        from src.scanner import run_monitor
        run_monitor()  # Should complete without error


def test_monitor_hold_to_settlement(tmp_path):
    """Monitor should NOT sell when within 7 days of settlement, even if profitable."""
    from src.position_store import PositionStore
    from datetime import datetime, timezone, timedelta

    db_path = tmp_path / "test.db"
    store = PositionStore(str(db_path))
    store.update_bot_state(balance=500.0, daily_pnl=0.0, weekly_pnl=0.0)

    # Market ending in 3 days
    end_date = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    store.upsert_market(
        market_id="mkt_hold",
        title="Hold test",
        yes_token_id="tok_yes_hold",
        no_token_id="tok_no_hold",
        yes_price=0.90,
        no_price=0.10,
        volume_24h=10000,
        end_date=end_date,
    )
    store.open_position(
        market_id="mkt_hold",
        type="C",
        direction="BUY_YES",
        entry_price=0.60,
        size_usdc=25.0,
        size_pct=0.05,
        take_profit=0,
        stop_loss=0.30,
        confidence=85,
        reasoning="Hold to settlement test",
    )
    store.close()

    with patch("src.scanner.DB_PATH", db_path), \
         patch("src.scanner.MarketDataCollector") as MockCollector, \
         patch("src.scanner.Trader") as MockTrader, \
         patch("src.scanner.DiscordReporter"):

        # Price is at 0.90 — profitable but within 7 days of settlement
        mock_collector = MockCollector.return_value
        mock_collector.fetch_price.return_value = 0.90

        mock_trader = MockTrader.return_value

        from src.scanner import run_monitor
        run_monitor()

        # Verify sell was NOT called (hold to settlement)
        mock_trader.sell.assert_not_called()

        # Verify position is still open
        store2 = PositionStore(str(db_path))
        open_positions = store2.get_open_positions()
        assert len(open_positions) == 1, "Position should still be open (hold to settlement)"
        store2.close()
```

**Step 2: Run tests**

Run: `.venv/bin/python3 -m pytest tests/test_monitor.py -v`

Expected: All 3 tests PASS

---

### Task 12: Run full test suite and verify

**Files:** None (verification only)

**Step 1: Run all tests**

Run: `.venv/bin/python3 -m pytest tests/ -v`

Expected: All tests PASS

**Step 2: Test manual dry-run of both modes**

Run scanner mode:
```bash
.venv/bin/python3 src/scanner.py --dry-run
```

Run monitor mode:
```bash
.venv/bin/python3 src/scanner.py --monitor
```

Both should complete without errors.

---

### Task 13: Deploy — reload launchd services

**Step 1: Stop existing scanner**

```bash
launchctl unload ~/Library/LaunchAgents/com.polybot.scanner.plist 2>/dev/null
```

**Step 2: Run setup to install new plists**

```bash
./setup.sh
```

**Step 3: Start both services**

```bash
./start.sh
```

**Step 4: Verify both are running**

```bash
launchctl list | grep polybot
```

Expected: both `com.polybot.scanner` and `com.polybot.monitor` listed.

**Step 5: Tail logs to confirm**

```bash
tail -f logs/scanner.log
```

Monitor entries should appear every ~1 minute, scanner entries every ~30 minutes.
