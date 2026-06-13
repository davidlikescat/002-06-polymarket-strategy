"""Tests for TypeADetector."""

import sys
import os
import unittest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), ".."),
)

from src.type_a_detector import TypeADetector


def _make_market(yes_price, no_price, volume=50000, market_id="m1"):
    return {
        "market_id": market_id,
        "title": "Test Market",
        "yes_price": yes_price,
        "no_price": no_price,
        "volume_24h": volume,
        "yes_token_id": "yes_tok_1",
        "no_token_id": "no_tok_1",
    }


class TestTypeADetector(unittest.TestCase):
    def setUp(self):
        self.detector = TypeADetector(threshold=0.98, min_volume=10000)

    def test_detects_opportunity(self):
        """yes=0.45, no=0.50, total=0.95 < 0.98 -> detected."""
        markets = [_make_market(yes_price=0.45, no_price=0.50)]
        results = self.detector.scan(markets)

        self.assertEqual(len(results), 1)
        opp = results[0]
        self.assertEqual(opp["type"], "A")
        self.assertAlmostEqual(opp["total"], 0.95)
        self.assertAlmostEqual(opp["edge"], 0.05)
        self.assertAlmostEqual(opp["edge_pct"], 0.05 / 0.95)
        self.assertEqual(opp["confidence"], 99)
        self.assertEqual(opp["market_id"], "m1")

    def test_no_opportunity(self):
        """yes=0.55, no=0.46, total=1.01 -> not detected."""
        markets = [_make_market(yes_price=0.55, no_price=0.46)]
        results = self.detector.scan(markets)

        self.assertEqual(len(results), 0)

    def test_low_volume_excluded(self):
        """total < threshold but volume=500 < 10000 -> excluded."""
        markets = [_make_market(yes_price=0.45, no_price=0.50, volume=500)]
        results = self.detector.scan(markets)

        self.assertEqual(len(results), 0)


if __name__ == "__main__":
    unittest.main()
