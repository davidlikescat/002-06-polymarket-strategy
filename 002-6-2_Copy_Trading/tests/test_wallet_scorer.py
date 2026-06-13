# tests/test_wallet_scorer.py
from src.wallet_scorer import WalletScorer, WalletScore


def test_score_from_trades():
    """Test scoring with mock trade data."""
    trades = [
        {"side": "BUY", "price": 0.40, "size": 10, "timestamp": "2026-01-01T00:00:00Z",
         "outcome": "Yes", "conditionId": "c1"},
        {"side": "BUY", "price": 0.30, "size": 15, "timestamp": "2026-01-05T00:00:00Z",
         "outcome": "Yes", "conditionId": "c2"},
        {"side": "BUY", "price": 0.50, "size": 8, "timestamp": "2026-01-10T00:00:00Z",
         "outcome": "No", "conditionId": "c3"},
    ]
    closed = [
        {"realizedPnl": 6.0, "avgPrice": 0.40, "conditionId": "c1",
         "title": "Will X happen?", "timestamp": "2026-01-15T00:00:00Z"},
        {"realizedPnl": 4.5, "avgPrice": 0.30, "conditionId": "c2",
         "title": "Will Y happen?", "timestamp": "2026-01-20T00:00:00Z"},
        {"realizedPnl": -4.0, "avgPrice": 0.50, "conditionId": "c3",
         "title": "Will Z happen?", "timestamp": "2026-01-25T00:00:00Z"},
    ]
    scorer = WalletScorer()
    result = scorer.compute_score(trades=trades, closed_positions=closed, account_age_days=150)
    assert isinstance(result, WalletScore)
    assert 0 <= result.total_score <= 100
    # 2 wins out of 3 = 66.7% win rate
    assert result.win_rate > 0.60


def test_passes_minimum():
    scorer = WalletScorer()
    good = WalletScore(
        win_rate=0.70, sharpe_ratio=1.5, hold_time_avg=8.0,
        account_age_days=200, monthly_trades=30, roi_per_trade=0.05,
        gain_loss_ratio=2.5, category_count=2, liquidity_pct=0.90,
        recent_activity=True, total_score=80,
    )
    assert scorer.passes_minimum(good) is True

    bad = WalletScore(
        win_rate=0.40, sharpe_ratio=0.3, hold_time_avg=1.0,
        account_age_days=10, monthly_trades=200, roi_per_trade=0.005,
        gain_loss_ratio=0.8, category_count=8, liquidity_pct=0.30,
        recent_activity=False, total_score=20,
    )
    assert scorer.passes_minimum(bad) is False
