"""Live API tests for MarketDataCollector.

These tests call the real Polymarket API (no auth required).
Internet connection is needed.
"""

import json
import sys
import os
import unittest

# Add project root to path so we can import src modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.market_data import MarketDataCollector


class TestMarketDataCollector(unittest.TestCase):
    """Test MarketDataCollector against live Polymarket APIs."""

    def setUp(self):
        self.collector = MarketDataCollector()

    def test_fetch_active_markets(self):
        """Verify fetch_active_markets returns a non-empty list of markets."""
        markets = self.collector.fetch_active_markets(limit=10)
        self.assertIsInstance(markets, list)
        self.assertGreater(len(markets), 0, "Expected at least one active market")

        # Basic structure check on first market
        first = markets[0]
        # Gamma API returns outcomes and clobTokenIds as JSON strings
        self.assertIn("outcomes", first)
        self.assertIn("clobTokenIds", first)
        self.assertIn("question", first)

    def test_fetch_prices(self):
        """Verify fetch_price returns a valid price for the first market's YES token."""
        markets = self.collector.fetch_active_markets(limit=5)
        self.assertGreater(len(markets), 0, "Need at least one market to test pricing")

        # Find a YES token from the first market with valid outcomes/clobTokenIds
        token_id = None
        for market in markets:
            try:
                outcomes_raw = market.get("outcomes", "[]")
                token_ids_raw = market.get("clobTokenIds", "[]")
                outcomes = json.loads(outcomes_raw) if isinstance(outcomes_raw, str) else outcomes_raw
                token_ids = json.loads(token_ids_raw) if isinstance(token_ids_raw, str) else token_ids_raw

                for outcome, tid in zip(outcomes, token_ids):
                    if outcome.upper() == "YES":
                        token_id = tid
                        break
            except (json.JSONDecodeError, TypeError):
                continue
            if token_id:
                break

        self.assertIsNotNone(token_id, "Could not find a YES token in any active market")

        price = self.collector.fetch_price(token_id)
        self.assertIsNotNone(price, f"Price should not be None for token {token_id}")
        self.assertIsInstance(price, float)
        self.assertGreaterEqual(price, 0.0)
        self.assertLessEqual(price, 1.0)


if __name__ == "__main__":
    unittest.main()
