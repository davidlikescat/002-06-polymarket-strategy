"""Wallet Scanner: discovers candidate wallets from Polymarket leaderboard."""

import logging
import time
import requests

logger = logging.getLogger(__name__)

# Leaderboard combos to scan
SCAN_COMBOS = [
    {"timePeriod": "MONTH", "orderBy": "PNL"},
    {"timePeriod": "MONTH", "orderBy": "VOL"},
    {"timePeriod": "WEEK", "orderBy": "PNL"},
    {"timePeriod": "ALL", "orderBy": "PNL"},
]


class WalletScanner:
    def __init__(self, data_api_url: str = "https://data-api.polymarket.com"):
        self.data_api_url = data_api_url

    def fetch_leaderboard(
        self,
        period: str = "MONTH",
        order_by: str = "PNL",
        limit: int = 50,
        category: str = "OVERALL",
    ) -> list[dict]:
        try:
            resp = requests.get(
                f"{self.data_api_url}/v1/leaderboard",
                params={
                    "timePeriod": period,
                    "orderBy": order_by,
                    "limit": limit,
                    "category": category,
                },
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"Leaderboard fetch failed ({period}/{order_by}): {e}")
            return []

    def scan(self) -> list[dict]:
        seen = set()
        candidates = []
        for combo in SCAN_COMBOS:
            results = self.fetch_leaderboard(
                period=combo["timePeriod"],
                order_by=combo["orderBy"],
            )
            for r in results:
                addr = r.get("proxyWallet", "")
                if addr and addr not in seen:
                    seen.add(addr)
                    candidates.append(r)
            time.sleep(0.5)  # rate limit courtesy
        logger.info(f"Scan complete: {len(candidates)} unique candidates from {len(SCAN_COMBOS)} combos")
        return candidates

    def run_scan_loop(self, interval: int = 21600, scorer=None, store=None, discord=None):
        """Run scan every `interval` seconds. Scores and updates wallets."""
        while True:
            try:
                candidates = self.scan()
                if scorer and store:
                    for c in candidates:
                        addr = c["proxyWallet"]
                        score_result = scorer.score(addr)
                        if score_result and score_result.total_score >= 70:
                            store.add_wallet(
                                address=addr,
                                nickname=c.get("userName", ""),
                                score=score_result.total_score,
                                win_rate=score_result.win_rate,
                                sharpe_ratio=score_result.sharpe_ratio,
                                hold_time_hours=score_result.hold_time_avg,
                            )
                            if discord:
                                discord.wallet_update("ADD", addr, c.get("userName", ""), score_result.total_score)
            except Exception as e:
                logger.error(f"Scan loop error: {e}")
            time.sleep(interval)
