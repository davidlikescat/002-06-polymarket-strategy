"""Polymarket API data collector for market data retrieval."""

import json
import time
from typing import Optional

import requests


class MarketDataCollector:
    """Collects market data from Polymarket's Gamma and CLOB APIs."""

    def __init__(self):
        self.gamma_url = "https://gamma-api.polymarket.com"
        self.clob_url = "https://clob.polymarket.com"
        self._cache: dict = {}
        self._cache_expiry: dict = {}
        self._cache_ttl = 300  # 5 minutes

    def _get_cached(self, key: str):
        """Return cached value if not expired, else None."""
        if key in self._cache and time.time() < self._cache_expiry.get(key, 0):
            return self._cache[key]
        return None

    def _set_cache(self, key: str, value):
        """Store value in cache with TTL."""
        self._cache[key] = value
        self._cache_expiry[key] = time.time() + self._cache_ttl

    def fetch_active_markets(self, limit: int = 100) -> list:
        """Fetch active markets sorted by 24h volume (descending).

        Uses a 5-minute cache to avoid excessive API calls.
        """
        cache_key = f"active_markets_{limit}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        try:
            resp = requests.get(
                f"{self.gamma_url}/markets",
                params={
                    "active": "true",
                    "closed": "false",
                    "order": "volume24hr",
                    "ascending": "false",
                    "limit": limit,
                },
                timeout=15,
            )
            resp.raise_for_status()
            markets = resp.json()
            self._set_cache(cache_key, markets)
            return markets
        except Exception as e:
            print(f"[MarketDataCollector] Error fetching active markets: {e}")
            return []

    def fetch_price(self, token_id: str) -> Optional[float]:
        """Fetch the buy-side price for a single token.

        Returns the price as a float, or None on failure.
        """
        try:
            resp = requests.get(
                f"{self.clob_url}/price",
                params={"token_id": token_id, "side": "buy"},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            return float(data.get("price", 0))
        except Exception as e:
            print(f"[MarketDataCollector] Error fetching price for {token_id}: {e}")
            return None

    def fetch_prices_batch(self, token_ids: list[str]) -> dict:
        """Fetch prices for multiple tokens via individual calls (batch).

        The CLOB /prices endpoint format varies; fall back to per-token fetching.
        Returns a dict mapping token_id -> price (float).
        """
        prices = {}
        for tid in token_ids:
            p = self.fetch_price(tid)
            if p is not None:
                prices[tid] = p
        return prices

    def fetch_orderbook(self, token_id: str) -> Optional[dict]:
        """Fetch the order book for a token.

        Returns the order book dict with bids/asks, or None on failure.
        """
        try:
            resp = requests.get(
                f"{self.clob_url}/book",
                params={"token_id": token_id},
                timeout=15,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"[MarketDataCollector] Error fetching orderbook for {token_id}: {e}")
            return None

    def get_market_snapshot(self, limit: int = 100) -> list[dict]:
        """Get a snapshot of active markets with parsed YES/NO token info and prices.

        Returns a list of dicts, each containing:
            market_id, title, yes_token_id, no_token_id,
            yes_price, no_price, volume_24h, end_date
        """
        from config.settings import EXCLUDED_EVENT_PREFIXES, EXCLUDED_EVENT_KEYWORDS

        markets = self.fetch_active_markets(limit=limit)
        parsed_markets = []

        for market in markets:
            # 스포츠/이스포츠 마켓 필터링
            events = market.get("events", [])
            if events and isinstance(events, list):
                event_slug = events[0].get("slug", "") if isinstance(events[0], dict) else ""
                prefix = event_slug.split("-")[0] if event_slug else ""
                if prefix in EXCLUDED_EVENT_PREFIXES:
                    continue
                if any(kw in event_slug for kw in EXCLUDED_EVENT_KEYWORDS):
                    continue
            try:
                # Parse tokens array if present (some API responses include it)
                tokens = market.get("tokens", [])
                yes_token_id = None
                no_token_id = None

                if tokens and isinstance(tokens, list) and isinstance(tokens[0], dict):
                    for token in tokens:
                        outcome = token.get("outcome", "").upper()
                        if outcome == "YES":
                            yes_token_id = token.get("token_id")
                        elif outcome == "NO":
                            no_token_id = token.get("token_id")
                else:
                    # Fall back to parsing outcomes + clobTokenIds JSON strings
                    outcomes_raw = market.get("outcomes", "[]")
                    token_ids_raw = market.get("clobTokenIds", "[]")

                    try:
                        outcomes = json.loads(outcomes_raw) if isinstance(outcomes_raw, str) else outcomes_raw
                        token_ids = json.loads(token_ids_raw) if isinstance(token_ids_raw, str) else token_ids_raw
                    except (json.JSONDecodeError, TypeError):
                        continue

                    if len(outcomes) != len(token_ids):
                        continue

                    for outcome, tid in zip(outcomes, token_ids):
                        if outcome.upper() == "YES":
                            yes_token_id = tid
                        elif outcome.upper() == "NO":
                            no_token_id = tid

                if not yes_token_id or not no_token_id:
                    continue

                parsed_markets.append({
                    "market_id": market.get("id"),
                    "title": market.get("question", market.get("title", "")),
                    "yes_token_id": yes_token_id,
                    "no_token_id": no_token_id,
                    "volume_24h": market.get("volume24hr", 0),
                    "end_date": market.get("endDate"),
                })
            except Exception as e:
                print(f"[MarketDataCollector] Error processing market: {e}")
                continue

        # M3: Batch fetch all prices at once instead of per-market
        all_token_ids = []
        for m in parsed_markets:
            all_token_ids.extend([m["yes_token_id"], m["no_token_id"]])

        prices = self.fetch_prices_batch(all_token_ids) if all_token_ids else {}

        snapshots = []
        for m in parsed_markets:
            yes_price = float(prices.get(m["yes_token_id"], 0) or 0)
            no_price = float(prices.get(m["no_token_id"], 0) or 0)

            # Fallback to individual fetch if batch returned 0
            if yes_price == 0:
                yes_price = self.fetch_price(m["yes_token_id"]) or 0
            if no_price == 0:
                no_price = self.fetch_price(m["no_token_id"]) or 0

            snapshots.append({
                **m,
                "yes_price": yes_price,
                "no_price": no_price,
            })

        return snapshots
