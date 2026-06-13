# Scan/Monitor Separation Design

## Goal

Split the single `run_scan()` function into two independent processes:
- **Scanner** (30min): AI opportunity scanning + trade execution (expensive, Claude CLI)
- **Monitor** (1min): Position price monitoring + exit execution (cheap, API price check)

This reduces stop-loss reaction time from 15 minutes to 1 minute (93% improvement) and accelerates profit-taking exits by 14x.

## Architecture

```
launchd (30min) → python scanner.py           → run_scan()    (AI 기회 스캔 + 매수)
launchd (1min)  → python scanner.py --monitor → run_monitor() (포지션 가격 체크 + 매도)
```

### Approach: Single File + 2 Entry Points

`scanner.py` contains both `run_scan()` and `run_monitor()`, selected by CLI argument `--monitor`. This minimizes code changes and keeps shared logic (imports, helpers, logging) in one place.

## Components

### run_scan() — Opportunity Scanner (30min)

Existing function, modified to **remove** position monitoring (Step 8).

Responsibilities:
1. Bot state load, halt check, PnL reset
2. Full market snapshot (200 markets)
3. Type C AI analysis (Claude CLI)
4. Risk gate + trade execution
5. Update last_scan_at

Does NOT monitor positions. Does NOT execute sell orders.

### run_monitor() — Position Monitor (1min)

New function, extracted from the monitoring portion of `run_scan()`.

Responsibilities:
1. Acquire `monitor.lock` (prevent duplicate monitors)
2. Load bot state, check halt status
3. Query open positions from DB
4. For each position: fetch current price via `fetch_price(token_id)`
5. Run `should_close_position()` for each
6. Execute sell orders for positions that trigger exit
7. Update PnL in bot_state
8. Discord alerts (sell events only, no spam)

### Price Fetching Strategy

| Process | Method | Volume |
|---------|--------|--------|
| Scanner | `get_market_snapshot(limit=200)` → batch prices | ~200 markets |
| Monitor | `fetch_price(token_id)` per position | ~5-10 tokens |

Monitor only needs prices for open positions (~10 max), so individual API calls are efficient (~1-2 seconds total).

## Concurrency Safety

### Lock Files

| Process | Lock File | Purpose |
|---------|-----------|---------|
| Scanner | `data/scanner.lock` | Prevent duplicate scanners |
| Monitor | `data/monitor.lock` | Prevent duplicate monitors |

Scanner and Monitor can run simultaneously. SQLite WAL mode handles concurrent reads/writes safely.

### Position Close Race Condition

After separation, only `run_monitor()` closes positions. `run_scan()` only opens positions. No race condition on close operations.

## Settings Changes

```python
# settings.py
SCAN_INTERVAL = 1800       # 30min (opportunity scan)  — was 900
MONITOR_INTERVAL = 60      # 1min (position monitoring) — new
```

## launchd Configuration

Two plist files:
- `com.polybot.scanner.plist` — StartInterval=1800, runs `scanner.py`
- `com.polybot.monitor.plist` — StartInterval=60, runs `scanner.py --monitor`

## Discord Notification Strategy

| Event | Source | Frequency |
|-------|--------|-----------|
| Scan start/complete | Scanner | Every 30min |
| Opportunity found | Scanner | When found |
| Trade executed (buy) | Scanner | When executed |
| Position closed (sell) | Monitor | When triggered |
| Position status summary | Monitor | Hourly only (not every minute) |

Monitor does NOT send status updates every minute — only on sell events and hourly summaries.

## Revenue Impact

| Improvement | Effect |
|-------------|--------|
| Stop-loss reaction: 15min → 1min | Up to 93% reduction in worst-case loss from delayed exits |
| Confidence exit: 15min → 1min | Capital recycling 14x faster after target price reached |
| AI scan: 15min → 30min | 50% reduction in Claude CLI cost, negligible impact on opportunity capture |

## Files to Modify

1. `src/scanner.py` — Add `run_monitor()`, modify `__main__`, remove monitoring from `run_scan()`
2. `config/settings.py` — Add MONITOR_INTERVAL, update SCAN_INTERVAL
3. `launchd/com.polybot.monitor.plist` — New file
4. `launchd/com.polybot.scanner.plist` — Update StartInterval
5. `setup.sh` — Install both plist files
6. `start.sh` / `stop.sh` — Handle both services
7. `tests/test_scanner.py` — New test file for run_monitor()
