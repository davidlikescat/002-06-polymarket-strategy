# tests/test_wallet_scanner.py
from unittest.mock import patch, MagicMock
from src.wallet_scanner import WalletScanner


def _mock_leaderboard_response():
    return [
        {"proxyWallet": "0xaaa", "userName": "trader1", "pnl": 5000, "vol": 100000},
        {"proxyWallet": "0xbbb", "userName": "trader2", "pnl": 3000, "vol": 80000},
    ]


@patch("src.wallet_scanner.requests.get")
def test_fetch_leaderboard(mock_get):
    mock_get.return_value = MagicMock(
        status_code=200,
        json=MagicMock(return_value=_mock_leaderboard_response()),
    )
    scanner = WalletScanner()
    results = scanner.fetch_leaderboard(period="MONTH", order_by="PNL", limit=2)
    assert len(results) == 2
    assert results[0]["proxyWallet"] == "0xaaa"


@patch("src.wallet_scanner.requests.get")
def test_scan_deduplicates(mock_get):
    mock_get.return_value = MagicMock(
        status_code=200,
        json=MagicMock(return_value=_mock_leaderboard_response()),
    )
    scanner = WalletScanner()
    candidates = scanner.scan()
    # Same 2 wallets returned 4 times (4 combos) → deduplicated to 2
    addresses = [c["proxyWallet"] for c in candidates]
    assert len(set(addresses)) == len(addresses)
