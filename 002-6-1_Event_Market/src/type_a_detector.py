"""Type A Arbitrage Detector for Polymarket.

Type A arbitrage: a single binary market where yes_price + no_price < 1.0,
meaning you can buy both sides for less than the guaranteed $1 payout.
"""


class TypeADetector:
    """Scans binary markets for Type A arbitrage opportunities."""

    def __init__(self, threshold: float = 0.98, min_volume: int = 10000):
        self.threshold = threshold
        self.min_volume = min_volume

    def scan(self, markets: list) -> list:
        """Scan a list of market dicts and return Type A opportunities.

        Each market dict is expected to have:
            market_id, title, yes_price, no_price, volume_24h,
            yes_token_id, no_token_id

        Returns a list of opportunity dicts for markets where:
            - volume_24h >= min_volume
            - yes_price + no_price < threshold
        """
        opportunities = []

        for market in markets:
            volume = market.get("volume_24h", 0)
            if volume < self.min_volume:
                continue

            yes_price = market["yes_price"]
            no_price = market["no_price"]
            total = yes_price + no_price

            if total >= self.threshold:
                continue

            edge = 1.0 - total
            edge_pct = edge / total

            opportunities.append(
                {
                    "market_id": market["market_id"],
                    "title": market.get("title", ""),
                    "type": "A",
                    "yes_price": yes_price,
                    "no_price": no_price,
                    "total": total,
                    "edge": edge,
                    "edge_pct": edge_pct,
                    "yes_token_id": market.get("yes_token_id", ""),
                    "no_token_id": market.get("no_token_id", ""),
                    "volume_24h": volume,
                    "confidence": 99,
                }
            )

        return opportunities
