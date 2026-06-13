"""Wallet Scorer: evaluates wallets on 10 criteria, produces composite score."""

import logging
import math
from dataclasses import dataclass
from typing import Optional

import requests

logger = logging.getLogger(__name__)


@dataclass
class WalletScore:
    win_rate: float = 0
    sharpe_ratio: float = 0
    hold_time_avg: float = 0
    account_age_days: int = 0
    monthly_trades: int = 0
    roi_per_trade: float = 0
    gain_loss_ratio: float = 0
    category_count: int = 0
    liquidity_pct: float = 0
    recent_activity: bool = False
    total_score: int = 0


class WalletScorer:
    def __init__(self, data_api_url: str = "https://data-api.polymarket.com"):
        self.data_api_url = data_api_url

    def fetch_trades(self, wallet: str, limit: int = 200) -> list[dict]:
        try:
            resp = requests.get(
                f"{self.data_api_url}/trades",
                params={"user": wallet, "limit": limit},
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"Fetch trades failed for {wallet[:10]}: {e}")
            return []

    def fetch_closed_positions(self, wallet: str, limit: int = 50) -> list[dict]:
        try:
            resp = requests.get(
                f"{self.data_api_url}/closed-positions",
                params={"user": wallet, "limit": limit, "sortBy": "REALIZEDPNL", "sortDirection": "DESC"},
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"Fetch closed positions failed for {wallet[:10]}: {e}")
            return []

    def compute_score(
        self,
        trades: list[dict],
        closed_positions: list[dict],
        account_age_days: int = 0,
    ) -> WalletScore:
        if not closed_positions:
            return WalletScore()

        # 1. Win Rate
        wins = sum(1 for p in closed_positions if float(p.get("realizedPnl", 0)) > 0)
        total = len(closed_positions)
        win_rate = wins / total if total else 0

        # 2. Sharpe Ratio (simplified: mean PnL / std PnL)
        pnls = [float(p.get("realizedPnl", 0)) for p in closed_positions]
        mean_pnl = sum(pnls) / len(pnls) if pnls else 0
        variance = sum((x - mean_pnl) ** 2 for x in pnls) / len(pnls) if len(pnls) > 1 else 1
        std_pnl = math.sqrt(variance) if variance > 0 else 1
        sharpe = mean_pnl / std_pnl if std_pnl > 0 else 0

        # 3. Hold Time (placeholder — needs timestamp diff)
        hold_time_avg = 8.0  # default estimate

        # 4. Account Age — passed in
        # 5. Monthly Trades (estimate from recent trades timestamps)
        monthly_trades = len(trades)
        if len(trades) >= 2:
            try:
                timestamps = sorted(
                    [int(t.get("timestamp", 0)) for t in trades if t.get("timestamp")],
                    reverse=True,
                )
                if len(timestamps) >= 2 and timestamps[0] > timestamps[-1]:
                    span_days = (timestamps[0] - timestamps[-1]) / 86400
                    if span_days > 0:
                        monthly_trades = int(len(timestamps) / span_days * 30)
            except (ValueError, TypeError):
                pass

        # 6. ROI per Trade
        rois = []
        for p in closed_positions:
            avg_price = float(p.get("avgPrice", 0))
            pnl_val = float(p.get("realizedPnl", 0))
            if avg_price > 0:
                rois.append(pnl_val / (avg_price * 10))  # normalized
        roi_per_trade = sum(rois) / len(rois) if rois else 0

        # 7. Gain/Loss Ratio
        gains = [p for p in pnls if p > 0]
        losses = [abs(p) for p in pnls if p < 0]
        avg_gain = sum(gains) / len(gains) if gains else 0
        avg_loss = sum(losses) / len(losses) if losses else 1
        gl_ratio = avg_gain / avg_loss if avg_loss > 0 else avg_gain

        # 8. Category Focus
        categories = set()
        for p in closed_positions:
            title = p.get("title", "").lower()
            if any(w in title for w in ["trump", "biden", "election", "president"]):
                categories.add("politics")
            elif any(w in title for w in ["bitcoin", "btc", "eth", "crypto"]):
                categories.add("crypto")
            elif any(w in title for w in ["israel", "iran", "war", "strike"]):
                categories.add("geopolitics")
            else:
                categories.add("other")
        category_count = len(categories)

        # 9. Liquidity — assume high if leaderboard trader
        liquidity_pct = 0.85

        # 10. Recent Activity
        recent_activity = len(trades) > 0

        # --- Composite Score (weighted 0-100) ---
        score = 0
        score += min(win_rate / 0.80, 1.0) * 15          # 15% weight
        score += min(max(sharpe, 0) / 2.0, 1.0) * 20     # 20% weight
        score += min(hold_time_avg / 12.0, 1.0) * 10      # 10% weight
        score += min(account_age_days / 365, 1.0) * 5     # 5% weight
        score += (1.0 if 10 <= monthly_trades <= 100 else 0.5) * 5  # 5%
        score += min(max(roi_per_trade, 0) / 0.10, 1.0) * 15  # 15%
        score += min(gl_ratio / 3.0, 1.0) * 15            # 15% weight
        score += (1.0 if category_count <= 3 else 0.3) * 5  # 5%
        score += liquidity_pct * 5                          # 5%
        score += (5 if recent_activity else 0)              # 5%

        return WalletScore(
            win_rate=win_rate,
            sharpe_ratio=round(sharpe, 2),
            hold_time_avg=hold_time_avg,
            account_age_days=account_age_days,
            monthly_trades=monthly_trades,
            roi_per_trade=round(roi_per_trade, 4),
            gain_loss_ratio=round(gl_ratio, 2),
            category_count=category_count,
            liquidity_pct=liquidity_pct,
            recent_activity=recent_activity,
            total_score=round(score),
        )

    def score(self, wallet_address: str) -> Optional[WalletScore]:
        trades = self.fetch_trades(wallet_address)
        closed = self.fetch_closed_positions(wallet_address)
        if not closed:
            return None
        return self.compute_score(trades, closed, account_age_days=180)

    def passes_minimum(self, s: WalletScore) -> bool:
        return (
            s.win_rate >= 0.55
            and s.sharpe_ratio >= 0.5
            and s.hold_time_avg >= 2.0
            and s.account_age_days >= 30
            and s.roi_per_trade >= 0.005
            and s.gain_loss_ratio >= 1.5
            and s.category_count <= 4
            and s.total_score >= 65
        )
