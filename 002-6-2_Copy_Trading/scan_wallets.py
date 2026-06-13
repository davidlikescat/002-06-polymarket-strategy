#!/usr/bin/env python3
"""Scan Polymarket leaderboard, score wallets, auto-register the best ones.

Usage:
    python scan_wallets.py              # Prune inactive + scan + auto-register
    python scan_wallets.py --dry-run    # Show results only (don't modify)
    python scan_wallets.py --top 20     # Show top 20 candidates with scores
    python scan_wallets.py --no-prune   # Skip pruning step
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.wallet_scanner import WalletScanner
from src.wallet_scorer import WalletScorer, WalletScore
from config.settings import WALLETS_JSON, PRUNE_INACTIVE_HOURS, MIN_WALLET_SCORE, DATA_API_URL


def get_last_trade_hours(address: str) -> float | None:
    """Fetch the most recent trade timestamp and return hours since then."""
    try:
        resp = requests.get(
            f"{DATA_API_URL}/trades",
            params={"user": address, "limit": 1},
            timeout=15,
        )
        resp.raise_for_status()
        trades = resp.json()
        if not trades:
            return None
        ts = int(trades[0].get("timestamp", 0))
        if ts == 0:
            return None
        now = int(datetime.now(timezone.utc).timestamp())
        return (now - ts) / 3600
    except Exception:
        return None


def prune_wallets(wallets_data: dict, scorer: WalletScorer) -> tuple[list, list]:
    """Remove inactive or underperforming wallets.

    Returns (kept, removed) where removed is list of (nickname, reason).
    """
    wallets = wallets_data.get("wallets", [])
    kept = []
    removed = []

    for w in wallets:
        address = w["address"]
        nickname = w.get("nickname", address[:10])

        # Check last trade time
        hours = get_last_trade_hours(address)
        if hours is not None and hours > PRUNE_INACTIVE_HOURS:
            removed.append((nickname, f"inactive {hours:.0f}h (limit: {PRUNE_INACTIVE_HOURS}h)"))
            continue

        # Re-score
        result = scorer.score(address)
        if result and result.total_score < MIN_WALLET_SCORE:
            removed.append((nickname, f"score dropped to {result.total_score} (min: {MIN_WALLET_SCORE})"))
            continue

        # Update score if we got a fresh one
        if result:
            w["score"] = result.total_score

        kept.append(w)
        time.sleep(0.3)  # rate limit courtesy

    return kept, removed


def main():
    parser = argparse.ArgumentParser(description="Scan & score Polymarket wallets")
    parser.add_argument("--dry-run", action="store_true", help="Show results only, don't register")
    parser.add_argument("--top", type=int, default=30, help="Show top N candidates")
    parser.add_argument("--no-prune", action="store_true", help="Skip pruning inactive wallets")
    args = parser.parse_args()

    print("=" * 60)
    print("  Polymarket Wallet Scanner")
    print("=" * 60)

    scorer = WalletScorer()

    # 0. Prune inactive/underperforming wallets
    wallets_data = json.loads(WALLETS_JSON.read_text()) if WALLETS_JSON.exists() else {
        "version": 1, "portfolio": {"total_budget": 75.0}, "wallets": []
    }

    if not args.no_prune and wallets_data.get("wallets"):
        print(f"\n[0/4] Pruning inactive wallets (>{PRUNE_INACTIVE_HOURS}h no trades)...")
        kept, removed = prune_wallets(wallets_data, scorer)
        for nickname, reason in removed:
            print(f"  REMOVE {nickname}: {reason}")
        if not removed:
            print("  All wallets active")
        else:
            print(f"  Kept {len(kept)}/{len(kept) + len(removed)} wallets")
            if not args.dry_run:
                wallets_data["wallets"] = kept
    else:
        print("\n[0/4] Prune skipped")

    # 1. Scan leaderboard
    scanner = WalletScanner()
    print("\n[1/4] Scanning leaderboard (4 combos)...")
    candidates = scanner.scan()
    print(f"      Found {len(candidates)} unique wallets")

    if not candidates:
        # Still save prune results even if scan fails
        if not args.no_prune and not args.dry_run:
            wallets_data["updated_at"] = datetime.now(timezone.utc).isoformat()
            WALLETS_JSON.write_text(json.dumps(wallets_data, indent=2))
        print("No candidates found. Check network connection.")
        return

    # 2. Score each candidate
    scored = []
    print(f"\n[2/4] Scoring top {args.top} candidates...")

    for i, c in enumerate(candidates[:args.top]):
        addr = c.get("proxyWallet", "")
        name = c.get("userName", "unknown")
        pnl = c.get("pnl", 0)

        result = scorer.score(addr)
        if result:
            scored.append({
                "address": addr,
                "nickname": name,
                "pnl": pnl,
                "score": result,
            })
            status = "PASS" if scorer.passes_minimum(result) else "FAIL"
            print(f"  [{i+1:2d}] {status} | {name[:15]:<15} | Score:{result.total_score:3d} | WR:{result.win_rate:.0%} | Sharpe:{result.sharpe_ratio:.1f} | G/L:{result.gain_loss_ratio:.1f}")
        else:
            print(f"  [{i+1:2d}] SKIP | {name[:15]:<15} | No closed positions")

    # 3. Filter passing wallets
    passing = [s for s in scored if scorer.passes_minimum(s["score"])]
    print(f"\n[3/4] Results: {len(passing)} wallets passed minimum criteria")

    if not passing:
        if not args.no_prune and not args.dry_run:
            wallets_data["updated_at"] = datetime.now(timezone.utc).isoformat()
            WALLETS_JSON.write_text(json.dumps(wallets_data, indent=2))
        print("\nNo wallets passed. Try --top 30 to scan more candidates.")
        print("Or lower MIN_WALLET_SCORE in config/settings.py")
        return

    # Show passing wallets
    print("\n" + "-" * 60)
    print("  PASSING WALLETS")
    print("-" * 60)
    for p in passing:
        s = p["score"]
        print(f"  {p['nickname'][:20]:<20} | {p['address'][:10]}... | Score:{s.total_score}")
        print(f"    WR:{s.win_rate:.0%} Sharpe:{s.sharpe_ratio} ROI:{s.roi_per_trade:.2%} G/L:{s.gain_loss_ratio:.1f}")

    if args.dry_run:
        print("\n[DRY RUN] No wallets modified. Remove --dry-run to apply changes.")
        return

    # 4. Auto-register to wallets.json (fill empty slots)
    existing = {w["address"] for w in wallets_data.get("wallets", [])}
    current_count = len(wallets_data.get("wallets", []))
    max_wallets = 8
    slots_available = max_wallets - current_count

    print(f"\n[4/4] Filling {slots_available} empty slot(s)...")

    passing.sort(key=lambda x: x["score"].total_score, reverse=True)
    added = 0

    for p in passing:
        if added >= slots_available:
            break
        if p["address"] in existing:
            continue

        # Assign category based on current portfolio composition
        current_cats = [w.get("category", "") for w in wallets_data.get("wallets", [])]
        grinder_count = current_cats.count("grinder")
        specialist_count = current_cats.count("specialist")
        whale_count = current_cats.count("whale")

        if grinder_count < 5:
            cat = "grinder"
        elif specialist_count < 2:
            cat = "specialist"
        elif whale_count < 1:
            cat = "whale"
        else:
            cat = "grinder"

        wallets_data["wallets"].append({
            "address": p["address"],
            "nickname": p["nickname"],
            "category": cat,
            "score": p["score"].total_score,
            "filters": {
                "copy_buy": True,
                "min_trade_size": 10,
                "price_range": [0.05, 0.90]
            }
        })
        added += 1
        existing.add(p["address"])
        print(f"  ADD  {p['nickname']} -> {cat} (Score: {p['score'].total_score})")

    if added == 0 and slots_available > 0:
        print("  No new qualifying wallets found to fill slots")

    wallets_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    WALLETS_JSON.write_text(json.dumps(wallets_data, indent=2))
    print(f"\nDone! {added} added. Total: {len(wallets_data['wallets'])} tracked wallets.")


if __name__ == "__main__":
    main()
