"""Tests for TypeCAnalyzer — parsing and filtering only (no Claude CLI calls)."""

import json
import sys
import unittest
from pathlib import Path

# Ensure project root is on sys.path so we can import src.type_c_analyzer
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.type_c_analyzer import TypeCAnalyzer


class TestTypeCAnalyzer(unittest.TestCase):

    def setUp(self):
        prompt_path = PROJECT_ROOT / "config" / "prompts" / "scan_prompt.md"
        self.analyzer = TypeCAnalyzer(
            prompt_path=prompt_path,
            min_confidence=70,
            min_edge_pct=0.02,
        )

    # ------------------------------------------------------------------
    # _parse_response
    # ------------------------------------------------------------------

    def test_parse_claude_response(self):
        """Valid JSON input with opportunities is parsed correctly."""
        raw = json.dumps(
            {
                "opportunities": [
                    {
                        "market_id": "0xabc",
                        "market_title": "Will X happen?",
                        "direction": "BUY_YES",
                        "current_price": 0.40,
                        "estimated_fair_value": 0.55,
                        "edge_pct": 0.15,
                        "confidence": 85,
                        "reasoning": "Strong evidence from recent data",
                        "time_sensitivity": "HIGH",
                    }
                ]
            }
        )
        result = self.analyzer._parse_response(raw)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["market_id"], "0xabc")
        self.assertEqual(result[0]["confidence"], 85)
        self.assertAlmostEqual(result[0]["edge_pct"], 0.15)

    def test_parse_nested_result(self):
        """Nested {"result": "..."} format from --output-format json."""
        inner = json.dumps(
            {
                "opportunities": [
                    {
                        "market_id": "0xdef",
                        "market_title": "Test",
                        "direction": "BUY_NO",
                        "current_price": 0.70,
                        "estimated_fair_value": 0.50,
                        "edge_pct": 0.20,
                        "confidence": 90,
                        "reasoning": "Overpriced",
                        "time_sensitivity": "LOW",
                    }
                ]
            }
        )
        raw = json.dumps({"result": inner})
        result = self.analyzer._parse_response(raw)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["market_id"], "0xdef")

    def test_parse_invalid_response(self):
        """Non-JSON text returns an empty list."""
        result = self.analyzer._parse_response("not json")
        self.assertEqual(result, [])

    def test_parse_empty_string(self):
        """Empty string returns an empty list."""
        result = self.analyzer._parse_response("")
        self.assertEqual(result, [])

    # ------------------------------------------------------------------
    # _filter_opportunities
    # ------------------------------------------------------------------

    def test_filter_low_confidence(self):
        """confidence=50 filtered out, confidence=85 kept."""
        opportunities = [
            {
                "market_id": "0x111",
                "market_title": "Low confidence",
                "edge_pct": 0.10,
                "confidence": 50,
            },
            {
                "market_id": "0x222",
                "market_title": "High confidence",
                "edge_pct": 0.10,
                "confidence": 85,
            },
        ]
        result = self.analyzer._filter_opportunities(opportunities)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["market_id"], "0x222")
        self.assertEqual(result[0]["type"], "C")

    def test_filter_low_edge(self):
        """edge_pct below threshold filtered out."""
        opportunities = [
            {
                "market_id": "0x333",
                "market_title": "Tiny edge",
                "edge_pct": 0.01,
                "confidence": 90,
            },
        ]
        result = self.analyzer._filter_opportunities(opportunities)
        self.assertEqual(len(result), 0)

    def test_filter_keeps_valid(self):
        """Both confidence and edge_pct above threshold pass."""
        opportunities = [
            {
                "market_id": "0x444",
                "market_title": "Good opportunity",
                "edge_pct": 0.05,
                "confidence": 80,
            },
        ]
        result = self.analyzer._filter_opportunities(opportunities)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["market_id"], "0x444")


if __name__ == "__main__":
    unittest.main()
