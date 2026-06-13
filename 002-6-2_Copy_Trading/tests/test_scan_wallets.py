# tests/test_scan_wallets.py
import time
from unittest.mock import patch, MagicMock
from src.wallet_scorer import WalletScorer, WalletScore
from scan_wallets import prune_wallets, get_last_trade_hours


def _make_wallet(address, nickname="test", category="grinder", score=88):
    return {
        "address": address,
        "nickname": nickname,
        "category": category,
        "score": score,
        "filters": {"copy_buy": True, "min_trade_size": 10, "price_range": [0.05, 0.9]},
    }


def _good_score(total=88):
    return WalletScore(
        win_rate=0.70, sharpe_ratio=1.5, hold_time_avg=8.0,
        account_age_days=200, monthly_trades=30, roi_per_trade=0.05,
        gain_loss_ratio=2.5, category_count=2, liquidity_pct=0.85,
        recent_activity=True, total_score=total,
    )


# --- get_last_trade_hours ---

@patch("scan_wallets.requests.get")
def test_last_trade_hours_recent(mock_get):
    """Wallet with a trade 2 hours ago returns ~2."""
    now_ts = int(time.time())
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{"timestamp": now_ts - 7200}]
    mock_resp.raise_for_status = MagicMock()
    mock_get.return_value = mock_resp

    hours = get_last_trade_hours("0xabc")
    assert hours is not None
    assert 1.9 <= hours <= 2.1


@patch("scan_wallets.requests.get")
def test_last_trade_hours_no_trades(mock_get):
    """Wallet with no trades returns None."""
    mock_resp = MagicMock()
    mock_resp.json.return_value = []
    mock_resp.raise_for_status = MagicMock()
    mock_get.return_value = mock_resp

    hours = get_last_trade_hours("0xabc")
    assert hours is None


@patch("scan_wallets.requests.get")
def test_last_trade_hours_api_error(mock_get):
    """API failure returns None (graceful degradation)."""
    mock_get.side_effect = Exception("timeout")
    hours = get_last_trade_hours("0xabc")
    assert hours is None


# --- prune_wallets ---

@patch("scan_wallets.get_last_trade_hours")
def test_prune_removes_inactive_wallet(mock_hours):
    """Wallets inactive >72h get removed."""
    mock_hours.return_value = 100.0  # 100 hours inactive
    scorer = WalletScorer()

    wallets_data = {"wallets": [_make_wallet("0x1", "inactive_guy")]}
    with patch.object(scorer, "score", return_value=_good_score()):
        kept, removed = prune_wallets(wallets_data, scorer)

    assert len(kept) == 0
    assert len(removed) == 1
    assert "inactive" in removed[0][1]


@patch("scan_wallets.get_last_trade_hours")
def test_prune_keeps_active_wallet(mock_hours):
    """Active wallets with good scores stay."""
    mock_hours.return_value = 5.0  # 5 hours ago
    scorer = WalletScorer()

    wallets_data = {"wallets": [_make_wallet("0x1", "active_guy")]}
    with patch.object(scorer, "score", return_value=_good_score(88)):
        kept, removed = prune_wallets(wallets_data, scorer)

    assert len(kept) == 1
    assert len(removed) == 0


@patch("scan_wallets.get_last_trade_hours")
def test_prune_removes_low_score_wallet(mock_hours):
    """Active but underperforming wallets get removed."""
    mock_hours.return_value = 5.0  # recently active
    scorer = WalletScorer()

    wallets_data = {"wallets": [_make_wallet("0x1", "bad_trader")]}
    with patch.object(scorer, "score", return_value=_good_score(50)):
        kept, removed = prune_wallets(wallets_data, scorer)

    assert len(kept) == 0
    assert len(removed) == 1
    assert "score dropped" in removed[0][1]


@patch("scan_wallets.get_last_trade_hours")
def test_prune_keeps_wallet_when_api_fails(mock_hours):
    """If API fails (hours=None), keep the wallet (benefit of the doubt)."""
    mock_hours.return_value = None
    scorer = WalletScorer()

    wallets_data = {"wallets": [_make_wallet("0x1", "unknown_status")]}
    with patch.object(scorer, "score", return_value=_good_score(88)):
        kept, removed = prune_wallets(wallets_data, scorer)

    assert len(kept) == 1
    assert len(removed) == 0


@patch("scan_wallets.get_last_trade_hours")
def test_prune_mixed_wallets(mock_hours):
    """Mixed scenario: 1 active, 1 inactive, 1 low score."""
    def hours_by_address(addr):
        return {"0x1": 5.0, "0x2": 100.0, "0x3": 10.0}[addr]
    mock_hours.side_effect = hours_by_address

    def score_by_address(addr):
        scores = {"0x1": _good_score(88), "0x3": _good_score(50)}
        return scores.get(addr, _good_score(88))

    scorer = WalletScorer()
    wallets_data = {"wallets": [
        _make_wallet("0x1", "good"),
        _make_wallet("0x2", "inactive"),
        _make_wallet("0x3", "bad_score"),
    ]}

    with patch.object(scorer, "score", side_effect=score_by_address):
        kept, removed = prune_wallets(wallets_data, scorer)

    assert len(kept) == 1
    assert kept[0]["nickname"] == "good"
    assert len(removed) == 2
