"""Type C Analyzer for Polymarket.

Type C arbitrage: uses Claude CLI to analyze market data and find
mispriced markets where the current price significantly deviates
from the estimated fair value.
"""

import json
import logging
import os
import re
import subprocess
from pathlib import Path
from typing import Union

logger = logging.getLogger(__name__)


class TypeCAnalyzer:
    """Analyzes markets via Claude CLI to find Type C mispricing opportunities."""

    def __init__(
        self,
        prompt_path: Union[str, Path] = None,
        min_confidence: int = 70,
        min_edge_pct: float = 0.02,
        timeout: int = 60,
        model: str = "sonnet",
    ):
        if prompt_path is None:
            prompt_path = (
                Path(__file__).parent.parent / "config" / "prompts" / "scan_prompt.md"
            )
        self.prompt_path = Path(prompt_path)
        self.min_confidence = min_confidence
        self.min_edge_pct = min_edge_pct
        self.timeout = timeout
        self.model = model

        self._scan_prompt = self.prompt_path.read_text(encoding="utf-8")

    def analyze(self, market_snapshot: list) -> list:
        """Build prompt from market data + scan_prompt.md, call Claude CLI, parse and filter.

        Args:
            market_snapshot: list of market dicts with keys like
                market_id, title, yes_price, no_price, volume_24h, etc.

        Returns:
            Filtered list of opportunity dicts from Claude's analysis.
        """
        if not market_snapshot:
            return []

        market_text = json.dumps(market_snapshot, indent=2, ensure_ascii=False)
        full_prompt = f"{self._scan_prompt}\n\n## 시장 데이터\n\n{market_text}"

        try:
            # ANTHROPIC_API_KEY가 있으면 API 크레딧(유료) 모드로 전환됨
            # unset해서 Max Plan 구독(무료) 인증 사용
            env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
            result = subprocess.run(
                [
                    "claude",
                    "-p",
                    full_prompt,
                    "--output-format",
                    "json",
                    "--max-turns",
                    "10",
                    "--model",
                    self.model,
                    "--allowedTools",
                    "WebSearch,WebFetch",
                ],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                env=env,
            )

            if result.returncode != 0:
                logger.error("Claude CLI failed (rc=%d): %s", result.returncode, result.stderr)
                return []

            raw = result.stdout.strip()
            logger.debug("Claude raw response (first 500 chars): %.500s", raw)
            opportunities = self._parse_response(raw)
            logger.info("Parsed %d opportunities (before filter)", len(opportunities))
            for opp in opportunities:
                logger.info(
                    "  -> %s | conf=%s | edge=%s | dir=%s",
                    opp.get("title", opp.get("market_id", "?"))[:50],
                    opp.get("confidence"),
                    opp.get("edge_pct"),
                    opp.get("direction"),
                )
            filtered = self._filter_opportunities(opportunities)
            logger.info("After filter (conf>=%d, edge>=%.2f): %d opportunities",
                       self.min_confidence, self.min_edge_pct, len(filtered))
            return filtered

        except subprocess.TimeoutExpired:
            logger.error("Claude CLI timed out after %ds", self.timeout)
            return []
        except FileNotFoundError:
            logger.error("Claude CLI not found. Is it installed and on PATH?")
            return []
        except Exception as exc:
            logger.error("Unexpected error calling Claude CLI: %s", exc)
            return []

    def _parse_response(self, raw: str) -> list:
        """Extract opportunities from Claude CLI JSON output.

        Handles:
            - Direct {"opportunities": [...]} structure
            - Nested {"result": "..."} from --output-format json
            - Fallback: find JSON object in free text
        Returns [] on any parse error.
        """
        if not raw:
            return []

        try:
            data = json.loads(raw)

            # Direct: {"opportunities": [...]}
            if isinstance(data, dict) and "opportunities" in data:
                return data["opportunities"]

            # Nested: {"result": "..."} from --output-format json
            if isinstance(data, dict) and "result" in data:
                inner = data["result"]
                if isinstance(inner, str):
                    # Try direct JSON parse first
                    try:
                        parsed = json.loads(inner)
                        if isinstance(parsed, dict) and "opportunities" in parsed:
                            return parsed["opportunities"]
                    except (json.JSONDecodeError, TypeError):
                        pass
                    # Extract JSON from markdown code block: ```json ... ```
                    code_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', inner, re.DOTALL)
                    if code_match:
                        try:
                            parsed = json.loads(code_match.group(1))
                            if isinstance(parsed, dict) and "opportunities" in parsed:
                                return parsed["opportunities"]
                        except (json.JSONDecodeError, TypeError):
                            pass
                    # Last resort: find any {"opportunities": [...]} in the result text
                    opp_match = re.search(r'\{[^{}]*"opportunities"\s*:\s*\[.*?\]\s*\}', inner, re.DOTALL)
                    if opp_match:
                        try:
                            parsed = json.loads(opp_match.group())
                            return parsed.get("opportunities", [])
                        except (json.JSONDecodeError, TypeError):
                            pass
                elif isinstance(inner, dict) and "opportunities" in inner:
                    return inner["opportunities"]

        except (json.JSONDecodeError, TypeError, KeyError):
            pass

        # Fallback: find JSON object containing "opportunities" in raw text
        try:
            match = re.search(r'\{[^{}]*"opportunities"\s*:\s*\[.*?\]\s*\}', raw, re.DOTALL)
            if match:
                data = json.loads(match.group())
                return data.get("opportunities", [])
        except (json.JSONDecodeError, TypeError):
            pass

        logger.warning("Could not parse Claude response: %.200s", raw)
        return []

    def _filter_opportunities(self, opportunities: list) -> list:
        """Keep only items with confidence >= min_confidence AND edge_pct >= min_edge_pct."""
        filtered = []
        for opp in opportunities:
            try:
                confidence = float(opp.get("confidence", 0))
                edge_pct = float(opp.get("edge_pct", 0))
            except (TypeError, ValueError):
                continue

            if confidence >= self.min_confidence and edge_pct >= self.min_edge_pct:
                opp["type"] = "C"
                filtered.append(opp)

        return filtered
