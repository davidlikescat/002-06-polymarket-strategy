"""Flask dashboard for Copy Trading Bot monitoring."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from flask import Flask, render_template_string
from config.settings import DB_PATH, INITIAL_BALANCE
from src.position_store import PositionStore

app = Flask(__name__)

TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<title>Copy Trading Bot</title>
<meta charset="utf-8">
<meta http-equiv="refresh" content="30">
<style>
body { font-family: monospace; background: #0d1117; color: #c9d1d9; padding: 20px; }
h1 { color: #58a6ff; }
table { border-collapse: collapse; width: 100%; margin: 10px 0; }
th, td { border: 1px solid #30363d; padding: 8px; text-align: left; }
th { background: #161b22; }
.positive { color: #3fb950; }
.negative { color: #f85149; }
.card { background: #161b22; border-radius: 8px; padding: 15px; margin: 10px 0; }
</style>
</head>
<body>
<h1>Copy Trading Bot Dashboard</h1>
<div class="card">
<h2>Portfolio</h2>
<p>Balance: ${{ "%.2f"|format(balance) }} | Daily P&L: <span class="{{ 'positive' if daily_pnl >= 0 else 'negative' }}">${{ "%+.2f"|format(daily_pnl) }}</span> | Weekly P&L: <span class="{{ 'positive' if weekly_pnl >= 0 else 'negative' }}">${{ "%+.2f"|format(weekly_pnl) }}</span></p>
<p>Open Positions: {{ open_count }}</p>
</div>
<div class="card">
<h2>Tracked Wallets ({{ wallets|length }})</h2>
<table>
<tr><th>Address</th><th>Nickname</th><th>Category</th><th>Score</th><th>Win Rate</th><th>Sharpe</th></tr>
{% for w in wallets %}
<tr>
<td>{{ w.wallet_address[:10] }}...</td>
<td>{{ w.nickname }}</td>
<td>{{ w.category }}</td>
<td>{{ w.score }}</td>
<td>{{ "%.0f"|format((w.win_rate or 0) * 100) }}%</td>
<td>{{ "%.2f"|format(w.sharpe_ratio or 0) }}</td>
</tr>
{% endfor %}
</table>
</div>
<div class="card">
<h2>Recent Trades</h2>
<table>
<tr><th>Time</th><th>Source</th><th>Side</th><th>Price</th><th>Cost</th><th>P&L</th><th>Status</th></tr>
{% for t in trades %}
<tr>
<td>{{ t.created_at[:19] }}</td>
<td>{{ t.source_wallet[:10] }}...</td>
<td>{{ t.side }}</td>
<td>{{ "%.4f"|format(t.copy_price) }}</td>
<td>${{ "%.2f"|format(t.cost_usd) }}</td>
<td class="{{ 'positive' if (t.pnl or 0) >= 0 else 'negative' }}">${{ "%+.2f"|format(t.pnl or 0) }}</td>
<td>{{ t.status }}</td>
</tr>
{% endfor %}
</table>
</div>
</body>
</html>
"""


@app.route("/")
def index():
    store = PositionStore(db_path=str(DB_PATH))
    wallets = store.get_active_wallets()
    trades = store.conn.execute(
        "SELECT * FROM copy_trades ORDER BY created_at DESC LIMIT 20"
    ).fetchall()
    trades = [dict(t) for t in trades]
    daily_pnl = store.get_daily_pnl()
    weekly_pnl = store.get_weekly_pnl()
    open_count = store.get_open_trade_count()
    store.conn.close()

    return render_template_string(
        TEMPLATE,
        balance=INITIAL_BALANCE,
        daily_pnl=daily_pnl,
        weekly_pnl=weekly_pnl,
        open_count=open_count,
        wallets=wallets,
        trades=trades,
    )


if __name__ == "__main__":
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    app.run(host="0.0.0.0", port=5001, debug=True)
