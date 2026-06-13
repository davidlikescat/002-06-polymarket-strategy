"""Polymarket Arbitrage Bot — Premium Dashboard.

Flask-based monitoring dashboard with Obsidian & Lime glassmorphism design.
Reads from the SQLite DB and auto-refreshes every 30 seconds.

Usage:
    python src/dashboard.py          # http://localhost:5050
    python src/dashboard.py --port 8080
"""

import argparse
import os
import sqlite3
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "bot.db"
LOG_PATH = PROJECT_ROOT / "logs" / "scanner.log"

load_dotenv(PROJECT_ROOT / ".env")
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"

app = Flask(__name__)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------
def _get_db():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _query(sql, params=()):
    conn = _get_db()
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def _query_one(sql, params=()):
    conn = _get_db()
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------
@app.route("/api/state")
def api_state():
    state = _query_one("SELECT * FROM bot_state WHERE id = 1")
    state["dry_run"] = DRY_RUN
    return jsonify(state)


@app.route("/api/positions")
def api_positions():
    positions = _query(
        "SELECT p.*, m.title FROM positions p LEFT JOIN markets m ON p.market_id = m.market_id ORDER BY p.opened_at DESC LIMIT 50"
    )
    return jsonify(positions)


@app.route("/api/positions/open")
def api_open_positions():
    positions = _query(
        "SELECT p.*, m.title FROM positions p LEFT JOIN markets m ON p.market_id = m.market_id WHERE p.status = 'open' ORDER BY p.opened_at DESC"
    )
    return jsonify(positions)


@app.route("/api/markets")
def api_markets():
    markets = _query("SELECT * FROM markets ORDER BY volume_24h DESC LIMIT 30")
    return jsonify(markets)


@app.route("/api/daily_pnl")
def api_daily_pnl():
    pnl = _query("SELECT * FROM daily_pnl ORDER BY date DESC LIMIT 30")
    return jsonify(pnl)


@app.route("/api/orders")
def api_orders():
    orders = _query("SELECT * FROM orders ORDER BY created_at DESC LIMIT 50")
    return jsonify(orders)


@app.route("/api/logs")
def api_logs():
    try:
        lines = LOG_PATH.read_text().strip().split("\n")[-50:]
        return jsonify({"lines": lines})
    except FileNotFoundError:
        return jsonify({"lines": ["No log file found."]})


@app.route("/api/stats")
def api_stats():
    total_trades = _query_one(
        "SELECT COUNT(*) as cnt FROM positions WHERE status != 'open'"
    )
    wins = _query_one(
        "SELECT COUNT(*) as cnt FROM positions WHERE status = 'closed' AND pnl > 0"
    )
    losses = _query_one(
        "SELECT COUNT(*) as cnt FROM positions WHERE status = 'closed' AND pnl <= 0"
    )
    total_pnl = _query_one(
        "SELECT COALESCE(SUM(pnl), 0) as total FROM positions WHERE status != 'open'"
    )
    open_count = _query_one(
        "SELECT COUNT(*) as cnt FROM positions WHERE status = 'open'"
    )
    open_value = _query_one(
        "SELECT COALESCE(SUM(size_usdc), 0) as total FROM positions WHERE status = 'open'"
    )
    return jsonify({
        "total_trades": total_trades.get("cnt", 0),
        "wins": wins.get("cnt", 0),
        "losses": losses.get("cnt", 0),
        "total_pnl": round(total_pnl.get("total", 0), 2),
        "open_positions": open_count.get("cnt", 0),
        "open_value": round(open_value.get("total", 0), 2),
    })


# ---------------------------------------------------------------------------
# Main page
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return DASHBOARD_HTML


DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PolyBot — Arbitrage Engine</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{
  --void:#000;--obsidian:#0a0a0a;--surface:#0c0c0c;
  --glass:rgba(255,255,255,.03);--glass-hover:rgba(255,255,255,.06);
  --glass-border:rgba(255,255,255,.1);--glass-border-hi:rgba(255,255,255,.18);
  --lime:#ccff00;--lime-dim:rgba(204,255,0,.3);--lime-glow:rgba(204,255,0,.15);
  --emerald:#10b981;--red:#ef4444;--amber:#f59e0b;--cyan:#06b6d4;--purple:#8b5cf6;
  --text:#ebebeb;--text2:rgba(235,235,235,.6);--text3:rgba(235,235,235,.3);
  --heading:'Space Grotesk',sans-serif;--mono:'JetBrains Mono',monospace;
  --r-xl:2rem;--r-lg:1.5rem;--r-md:1rem;
  --blur:blur(16px);--ease:cubic-bezier(.4,0,.2,1);
}
*{margin:0;padding:0;box-sizing:border-box}

body{font-family:var(--heading);background:var(--void);color:var(--text);min-height:100vh}

/* Grid overlay */
body::before{content:'';position:fixed;inset:0;
  background-image:linear-gradient(rgba(255,255,255,.025) 1px,transparent 1px),
    linear-gradient(90deg,rgba(255,255,255,.025) 1px,transparent 1px);
  background-size:60px 60px;pointer-events:none;z-index:0}

/* Noise texture */
body::after{content:'';position:fixed;inset:0;opacity:.15;
  background-image:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.5'/%3E%3C/svg%3E");
  pointer-events:none;z-index:0}

/* ===== FLOATING SHELL ===== */
.shell{position:relative;z-index:1;max-width:1440px;margin:20px auto;
  background:var(--surface);border-radius:var(--r-xl);
  box-shadow:0 0 0 1px var(--glass-border),0 25px 80px rgba(0,0,0,.6);
  overflow:hidden;min-height:calc(100vh - 40px)}

/* Glow sphere */
.shell::before{content:'';position:absolute;top:-200px;right:-100px;
  width:500px;height:500px;border-radius:50%;
  background:radial-gradient(circle,var(--lime-glow) 0%,transparent 70%);
  filter:blur(120px);pointer-events:none}

.shell::after{content:'';position:absolute;bottom:-150px;left:-80px;
  width:400px;height:400px;border-radius:50%;
  background:radial-gradient(circle,rgba(16,185,129,.08) 0%,transparent 70%);
  filter:blur(120px);pointer-events:none}

/* ===== HEADER / NAV ===== */
.nav{position:sticky;top:0;z-index:100;padding:16px 32px;
  display:flex;justify-content:space-between;align-items:center;
  background:rgba(12,12,12,.8);backdrop-filter:var(--blur);
  border-bottom:1px solid var(--glass-border)}

.nav-logo{display:flex;align-items:center;gap:12px}
.logo-icon{width:36px;height:36px;background:var(--lime);border-radius:10px;
  display:flex;align-items:center;justify-content:center;
  font-family:var(--heading);font-weight:700;font-size:18px;color:#000}
.logo-text{font-size:18px;font-weight:600;letter-spacing:-.03em}
.logo-sub{font-family:var(--mono);font-size:9px;text-transform:uppercase;
  letter-spacing:.2em;color:var(--text3);margin-top:2px}

.nav-center{display:flex;gap:4px;padding:4px;
  background:rgba(255,255,255,.05);backdrop-filter:var(--blur);
  border-radius:9999px;border:1px solid var(--glass-border)}
.nav-pill{padding:6px 16px;border-radius:9999px;font-size:12px;
  font-weight:500;color:var(--text2);cursor:pointer;transition:all .2s var(--ease);
  user-select:none}
.nav-pill:hover{color:var(--text);background:rgba(255,255,255,.04)}
.nav-pill.active{background:var(--glass-hover);color:var(--text)}

.nav-right{display:flex;align-items:center;gap:16px}

.sys-tag{display:flex;align-items:center;gap:6px;
  font-family:var(--mono);text-transform:uppercase;
  letter-spacing:.2em;font-size:10px;color:var(--text2)}
.sys-dot{width:6px;height:6px;border-radius:50%;background:var(--lime);
  animation:pulse 2s infinite ease-in-out}
.sys-dot.red{background:var(--red)}

.mode-tag{padding:4px 12px;border-radius:9999px;font-family:var(--mono);
  font-size:10px;font-weight:700;letter-spacing:.1em}
.mode-dry{background:rgba(204,255,0,.12);color:var(--lime);
  border:1px solid var(--lime-dim)}
.mode-live{background:rgba(239,68,68,.12);color:var(--red);
  border:1px solid rgba(239,68,68,.3)}

@keyframes pulse{0%,100%{opacity:1}50%{opacity:.3}}

/* ===== CONTENT ===== */
.content{position:relative;padding:28px 32px}

/* ===== HERO METRICS ===== */
.hero{display:grid;grid-template-columns:2fr 1fr 1fr 1fr;gap:16px;margin-bottom:24px}

.hero-main{background:var(--glass);backdrop-filter:var(--blur);
  border:1px solid var(--glass-border);border-radius:var(--r-xl);
  padding:32px;position:relative;overflow:hidden}
.hero-main::after{content:'';position:absolute;top:-40px;right:-40px;
  width:200px;height:200px;border-radius:50%;
  background:radial-gradient(circle,var(--lime-glow),transparent 70%);
  filter:blur(60px)}
.hero-label{font-family:var(--mono);font-size:10px;text-transform:uppercase;
  letter-spacing:.2em;color:var(--lime);margin-bottom:8px;
  display:flex;align-items:center;gap:6px}
.hero-label::before{content:'';width:8px;height:2px;background:var(--lime)}
.hero-value{font-size:48px;font-weight:300;letter-spacing:-.06em;
  font-family:var(--heading);line-height:1}
.hero-sub{font-family:var(--mono);font-size:12px;color:var(--text2);margin-top:8px}

.metric-glass{background:var(--glass);backdrop-filter:var(--blur);
  border:1px solid var(--glass-border);border-radius:var(--r-xl);
  padding:24px;transition:all .3s var(--ease)}
.metric-glass:hover{border-color:var(--glass-border-hi);
  background:var(--glass-hover);transform:translateY(-2px)}
.metric-label{font-family:var(--mono);font-size:10px;text-transform:uppercase;
  letter-spacing:.2em;color:var(--text3);margin-bottom:10px}
.metric-val{font-size:28px;font-weight:300;letter-spacing:-.04em;line-height:1}
.metric-sub{font-family:var(--mono);font-size:11px;color:var(--text3);margin-top:6px}

/* ===== BENTO GRID ===== */
.bento{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}

.glass-card{background:var(--glass);backdrop-filter:var(--blur);
  border:1px solid var(--glass-border);border-radius:var(--r-xl);
  overflow:hidden;transition:border-color .3s var(--ease)}
.glass-card:hover{border-color:var(--lime-dim)}
.glass-card.full{grid-column:1/-1}

.card-head{display:flex;justify-content:space-between;align-items:center;
  padding:20px 24px 16px;border-bottom:1px solid rgba(255,255,255,.05)}
.card-title{font-family:var(--mono);font-size:10px;text-transform:uppercase;
  letter-spacing:.2em;color:var(--text2);font-weight:600}
.card-badge{font-family:var(--mono);font-size:10px;padding:3px 10px;
  border-radius:9999px;font-weight:600}

.card-body{padding:20px 24px;max-height:350px;overflow-y:auto}
.card-body::-webkit-scrollbar{width:3px}
.card-body::-webkit-scrollbar-thumb{background:rgba(255,255,255,.1);border-radius:3px}

/* ===== TABLES ===== */
.tbl{width:100%;border-collapse:collapse;font-size:12px}
.tbl th{text-align:left;padding:8px 10px;font-family:var(--mono);font-size:9px;
  text-transform:uppercase;letter-spacing:.15em;color:var(--text3);font-weight:600;
  border-bottom:1px solid rgba(255,255,255,.06);position:sticky;top:0;
  background:rgba(12,12,12,.95);backdrop-filter:var(--blur)}
.tbl td{padding:10px;font-family:var(--mono);font-size:11px;color:var(--text2);
  border-bottom:1px solid rgba(255,255,255,.03);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:200px}
.tbl tr:hover td{background:rgba(204,255,0,.02);color:var(--text)}

.tag{display:inline-block;padding:2px 8px;border-radius:6px;
  font-family:var(--mono);font-size:9px;font-weight:700;letter-spacing:.05em}
.tag-a{background:rgba(6,182,212,.12);color:var(--cyan)}
.tag-c{background:rgba(139,92,246,.12);color:var(--purple)}
.tag-open{background:rgba(204,255,0,.1);color:var(--lime)}
.tag-closed{background:rgba(255,255,255,.05);color:var(--text3)}

/* ===== MARKETS ===== */
.mkt-row{display:flex;justify-content:space-between;align-items:center;
  padding:10px 0;border-bottom:1px solid rgba(255,255,255,.04)}
.mkt-row:last-child{border-bottom:none}
.mkt-row:hover{background:rgba(204,255,0,.02);margin:0 -24px;padding:10px 24px}
.mkt-title{font-size:13px;font-weight:400;flex:1;margin-right:12px;
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mkt-prices{display:flex;gap:12px;font-family:var(--mono);font-size:11px}
.p-yes{color:var(--lime)}
.p-no{color:var(--red)}
.p-sum{color:var(--text3);font-size:10px}

/* ===== PNL BARS ===== */
.pnl-bars{display:flex;flex-direction:column;gap:6px}
.pnl-row{display:flex;align-items:center;gap:10px;font-family:var(--mono);font-size:11px}
.pnl-date{width:70px;color:var(--text3);flex-shrink:0}
.pnl-track{flex:1;height:24px;background:rgba(255,255,255,.02);
  border-radius:6px;overflow:hidden}
.pnl-fill{height:100%;border-radius:6px;min-width:2px;transition:width .6s var(--ease)}
.pnl-pos{background:linear-gradient(90deg,var(--emerald),rgba(16,185,129,.4))}
.pnl-neg{background:linear-gradient(90deg,var(--red),rgba(239,68,68,.4))}
.pnl-val{width:65px;text-align:right;flex-shrink:0;font-weight:600}

/* ===== LOGS ===== */
.log-view{font-family:var(--mono);font-size:10px;line-height:1.8;
  color:var(--text3);max-height:280px;overflow-y:auto}
.log-view::-webkit-scrollbar{width:3px}
.log-view::-webkit-scrollbar-thumb{background:rgba(255,255,255,.1);border-radius:3px}
.log-line{padding:0 4px}
.log-info{color:var(--cyan)}
.log-warn{color:var(--amber)}
.log-error{color:var(--red)}

/* ===== EMPTY ===== */
.empty{text-align:center;padding:40px 20px;color:var(--text3);font-size:12px;
  font-family:var(--mono)}
.empty-icon{font-size:24px;margin-bottom:8px;opacity:.2}

/* ===== COLORS ===== */
.c-lime{color:var(--lime)}.c-green{color:var(--emerald)}
.c-red{color:var(--red)}.c-cyan{color:var(--cyan)}
.c-purple{color:var(--purple)}.c-amber{color:var(--amber)}

/* ===== STATUS PILL (bottom) ===== */
.status-float{position:fixed;bottom:20px;right:20px;z-index:200;
  background:rgba(12,12,12,.9);backdrop-filter:var(--blur);
  border:1px solid var(--glass-border);border-radius:9999px;
  padding:8px 16px;display:flex;align-items:center;gap:8px;
  font-family:var(--mono);font-size:10px;color:var(--text3);
  letter-spacing:.1em;text-transform:uppercase}

/* ===== ANIMATIONS ===== */
@keyframes fadeUp{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
.hero-main,.metric-glass,.glass-card{animation:fadeUp .5s var(--ease) both}
.metric-glass:nth-child(2){animation-delay:.05s}
.metric-glass:nth-child(3){animation-delay:.1s}
.metric-glass:nth-child(4){animation-delay:.15s}

@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}

/* ===== SECTION VIEWS ===== */
.view{display:none}
.view.active{display:block}

/* ===== RESPONSIVE ===== */
@media(max-width:1024px){
  .shell{margin:10px;border-radius:var(--r-lg)}
  .hero{grid-template-columns:1fr 1fr}
  .sec-metrics{grid-template-columns:1fr 1fr !important}
  .bento{grid-template-columns:1fr}
  .content,.nav{padding-left:20px;padding-right:20px}
  .nav-center{overflow-x:auto;-webkit-overflow-scrolling:touch;flex-shrink:1;min-width:0}
  .nav-pill{white-space:nowrap;flex-shrink:0}
}
@media(max-width:640px){
  .hero{grid-template-columns:1fr}
  .hero-value{font-size:36px}
  .sec-metrics{grid-template-columns:1fr !important}
  .nav{flex-wrap:wrap;gap:10px;padding:12px 16px}
  .nav-center{order:3;width:100%;justify-content:center}
  .nav-right{margin-left:auto}
}
</style>
</head>
<body>
<div class="shell">

  <!-- NAV -->
  <div class="nav">
    <div class="nav-logo">
      <div class="logo-icon">P</div>
      <div>
        <div class="logo-text">PolyBot</div>
        <div class="logo-sub">Arbitrage Engine v1.0</div>
      </div>
    </div>
    <div class="nav-center">
      <div class="nav-pill active" onclick="switchView('dashboard',this)">Dashboard</div>
      <div class="nav-pill" onclick="switchView('markets',this)">Markets</div>
      <div class="nav-pill" onclick="switchView('trades',this)">Trades</div>
      <div class="nav-pill" onclick="switchView('logs',this)">Logs</div>
    </div>
    <div class="nav-right">
      <span class="mode-tag" id="modeBadge">DRY RUN</span>
      <div class="sys-tag">
        <span class="sys-dot" id="statusDot"></span>
        <span id="statusText">LOADING</span>
      </div>
    </div>
  </div>

  <!-- CONTENT -->
  <div class="content">

    <!-- HERO METRICS -->
    <div class="hero">
      <div class="hero-main">
        <div class="hero-label">Portfolio Balance</div>
        <div class="hero-value" id="mBalance">$--</div>
        <div class="hero-sub" id="mBalanceSub">Last scan: --</div>
      </div>
      <div class="metric-glass">
        <div class="metric-label">Daily P&L</div>
        <div class="metric-val" id="mDaily">--</div>
        <div class="metric-sub" id="mDailySub">--</div>
      </div>
      <div class="metric-glass">
        <div class="metric-label">Weekly P&L</div>
        <div class="metric-val" id="mWeekly">--</div>
        <div class="metric-sub" id="mWeeklySub">--</div>
      </div>
      <div class="metric-glass">
        <div class="metric-label">Win Rate</div>
        <div class="metric-val c-lime" id="mWinRate">--</div>
        <div class="metric-sub" id="mWinSub">--</div>
      </div>
    </div>

    <!-- SECONDARY METRICS -->
    <div class="sec-metrics" style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-bottom:24px">
      <div class="metric-glass">
        <div class="metric-label">Total P&L</div>
        <div class="metric-val" id="mTotalPnl">--</div>
        <div class="metric-sub" id="mTotalSub">--</div>
      </div>
      <div class="metric-glass">
        <div class="metric-label">Open Positions</div>
        <div class="metric-val c-purple" id="mOpenPos">0</div>
        <div class="metric-sub" id="mOpenSub">$0 deployed</div>
      </div>
      <div class="metric-glass">
        <div class="metric-label">Markets Watched</div>
        <div class="metric-val c-cyan" id="mMarkets">0</div>
        <div class="metric-sub">Live scanning</div>
      </div>
    </div>

    <!-- DASHBOARD VIEW (default) -->
    <div id="view-dashboard" class="view active">
    <div class="bento">
      <div class="glass-card">
        <div class="card-head">
          <span class="card-title">Open Positions</span>
          <span class="card-badge" style="background:rgba(204,255,0,.1);color:var(--lime)" id="openBadge">0</span>
        </div>
        <div class="card-body" id="openBody">
          <div class="empty"><div class="empty-icon">&#9675;</div>No open positions</div>
        </div>
      </div>
      <div class="glass-card">
        <div class="card-head">
          <span class="card-title">Watched Markets</span>
          <span class="card-badge" style="background:rgba(6,182,212,.1);color:var(--cyan)" id="mktBadge">0</span>
        </div>
        <div class="card-body" id="mktBody">
          <div class="empty"><div class="empty-icon">&#9675;</div>No markets cached</div>
        </div>
      </div>
      <div class="glass-card">
        <div class="card-head">
          <span class="card-title">Trade History</span>
          <span class="card-badge" style="background:rgba(139,92,246,.1);color:var(--purple)" id="tradeBadge">0</span>
        </div>
        <div class="card-body" id="tradeBody">
          <div class="empty"><div class="empty-icon">&#9675;</div>No trades yet</div>
        </div>
      </div>
      <div class="glass-card">
        <div class="card-head">
          <span class="card-title">Daily P&L</span>
        </div>
        <div class="card-body" id="pnlBody">
          <div class="empty"><div class="empty-icon">&#9675;</div>No P&L data</div>
        </div>
      </div>
      <div class="glass-card full">
        <div class="card-head">
          <span class="card-title">Scanner Logs</span>
          <span class="card-badge" style="background:rgba(204,255,0,.08);color:var(--lime)">LIVE</span>
        </div>
        <div class="card-body">
          <div class="log-view" id="logBody">Loading...</div>
        </div>
      </div>
    </div>
    </div>

    <!-- MARKETS VIEW -->
    <div id="view-markets" class="view">
      <div class="glass-card" style="margin-bottom:16px">
        <div class="card-head">
          <span class="card-title">All Watched Markets</span>
          <span class="card-badge" style="background:rgba(6,182,212,.1);color:var(--cyan)" id="mktBadge2">0</span>
        </div>
        <div class="card-body" id="mktBodyFull" style="max-height:none">
          <div class="empty"><div class="empty-icon">&#9675;</div>No markets cached</div>
        </div>
      </div>
    </div>

    <!-- TRADES VIEW -->
    <div id="view-trades" class="view">
      <div class="bento">
        <div class="glass-card">
          <div class="card-head">
            <span class="card-title">Open Positions</span>
            <span class="card-badge" style="background:rgba(204,255,0,.1);color:var(--lime)" id="openBadge2">0</span>
          </div>
          <div class="card-body" id="openBodyFull" style="max-height:none">
            <div class="empty"><div class="empty-icon">&#9675;</div>No open positions</div>
          </div>
        </div>
        <div class="glass-card">
          <div class="card-head">
            <span class="card-title">Recent Orders</span>
            <span class="card-badge" style="background:rgba(245,158,11,.1);color:var(--amber)" id="orderBadge">0</span>
          </div>
          <div class="card-body" id="orderBody" style="max-height:none">
            <div class="empty"><div class="empty-icon">&#9675;</div>No orders yet</div>
          </div>
        </div>
        <div class="glass-card full">
          <div class="card-head">
            <span class="card-title">Trade History</span>
            <span class="card-badge" style="background:rgba(139,92,246,.1);color:var(--purple)" id="tradeBadge2">0</span>
          </div>
          <div class="card-body" id="tradeBodyFull" style="max-height:none">
            <div class="empty"><div class="empty-icon">&#9675;</div>No trades yet</div>
          </div>
        </div>
      </div>
    </div>

    <!-- LOGS VIEW -->
    <div id="view-logs" class="view">
      <div class="glass-card">
        <div class="card-head">
          <span class="card-title">Scanner Logs</span>
          <span class="card-badge" style="background:rgba(204,255,0,.08);color:var(--lime)">LIVE</span>
        </div>
        <div class="card-body" style="max-height:none">
          <div class="log-view" id="logBodyFull" style="max-height:600px">Loading...</div>
        </div>
      </div>
    </div>
  </div>
</div>

<!-- Status float -->
<div class="status-float">
  <span class="sys-dot" style="width:5px;height:5px"></span>
  <span id="refreshTimer">30s</span>
</div>

<script>
let countdown=30;
async function f(u){try{const r=await fetch(u);return await r.json()}catch(e){return null}}
function pc(v){return v>0?'c-green':v<0?'c-red':''}
function ps(v){return v>0?'+':''}
function ta(s){if(!s)return'--';const d=new Date(s),n=new Date(),sec=Math.floor((n-d)/1e3);
  if(sec<60)return sec+'s ago';if(sec<3600)return Math.floor(sec/60)+'m ago';
  if(sec<86400)return Math.floor(sec/3600)+'h ago';return Math.floor(sec/86400)+'d ago'}

/* ===== TAB SWITCHING ===== */
function switchView(name,el){
  document.querySelectorAll('.view').forEach(v=>v.classList.remove('active'));
  document.getElementById('view-'+name).classList.add('active');
  document.querySelectorAll('.nav-pill').forEach(p=>p.classList.remove('active'));
  el.classList.add('active');
}

/* ===== RENDER HELPERS ===== */
function renderOpenPositions(open){
  if(open.length===0)return '<div class="empty"><div class="empty-icon">&#9675;</div>No open positions</div>';
  let h='<table class="tbl"><thead><tr><th>Market</th><th>Type</th><th>Entry</th><th>Current</th><th>Size</th><th>P&L</th></tr></thead><tbody>';
  open.forEach(p=>{
    const pp=p.entry_price?((p.current_price-p.entry_price)/p.entry_price*100):0;
    h+='<tr><td title="'+(p.title||'')+'">'+((p.title||p.market_id||'--').substring(0,28))+'</td>';
    h+='<td><span class="tag tag-'+(p.type||'').toLowerCase()+'">'+(p.type||'--')+'</span></td>';
    h+='<td>'+(p.entry_price||0).toFixed(4)+'</td>';
    h+='<td>'+(p.current_price||0).toFixed(4)+'</td>';
    h+='<td>$'+(p.size_usdc||0).toFixed(2)+'</td>';
    h+='<td class="'+pc(pp)+'">'+ps(pp)+pp.toFixed(2)+'%</td></tr>';
  });
  return h+'</tbody></table>';
}
function renderClosedPositions(closed){
  if(closed.length===0)return '<div class="empty"><div class="empty-icon">&#9675;</div>No trades yet</div>';
  let h='<table class="tbl"><thead><tr><th>Market</th><th>Type</th><th>P&L</th><th>Status</th><th>Closed</th></tr></thead><tbody>';
  closed.forEach(p=>{
    h+='<tr><td title="'+(p.title||'')+'">'+((p.title||p.market_id||'--').substring(0,26))+'</td>';
    h+='<td><span class="tag tag-'+(p.type||'').toLowerCase()+'">'+(p.type||'--')+'</span></td>';
    h+='<td class="'+pc(p.pnl)+'">'+ps(p.pnl)+'$'+Math.abs(p.pnl||0).toFixed(2)+'</td>';
    h+='<td><span class="tag tag-closed">'+(p.status||'--')+'</span></td>';
    h+='<td>'+ta(p.closed_at)+'</td></tr>';
  });
  return h+'</tbody></table>';
}
function renderMarkets(markets){
  if(!markets||markets.length===0)return '<div class="empty"><div class="empty-icon">&#9675;</div>No markets cached</div>';
  let h='';
  markets.forEach(m=>{
    const s=((m.yes_price||0)+(m.no_price||0)).toFixed(4);
    h+='<div class="mkt-row"><div class="mkt-title">'+(m.title||m.market_id)+'</div>';
    h+='<div class="mkt-prices"><span class="p-yes">Y '+(m.yes_price||0).toFixed(2)+'</span>';
    h+='<span class="p-no">N '+(m.no_price||0).toFixed(2)+'</span>';
    h+='<span class="p-sum">&Sigma; '+s+'</span></div></div>';
  });
  return h;
}
function renderLogs(lines){
  let h='';
  lines.forEach(l=>{
    let c='log-line';
    if(l.includes('[ERROR]')||l.includes('Error'))c+=' log-error';
    else if(l.includes('[WARN]'))c+=' log-warn';
    else if(l.includes('[INFO]'))c+=' log-info';
    h+='<div class="'+c+'">'+l.replace(/</g,'&lt;')+'</div>';
  });
  return h;
}
function renderOrders(orders){
  if(!orders||orders.length===0)return '<div class="empty"><div class="empty-icon">&#9675;</div>No orders yet</div>';
  let h='<table class="tbl"><thead><tr><th>Market</th><th>Side</th><th>Price</th><th>Size</th><th>Status</th><th>Time</th></tr></thead><tbody>';
  orders.forEach(o=>{
    h+='<tr><td>'+(o.market_id||'--').substring(0,12)+'...</td>';
    h+='<td><span class="tag '+(o.side==='BUY'?'tag-a':'tag-c')+'">'+(o.side||'--')+'</span></td>';
    h+='<td>'+(o.price||0).toFixed(4)+'</td>';
    h+='<td>$'+(o.size_usdc||0).toFixed(2)+'</td>';
    h+='<td>'+(o.status||'--')+'</td>';
    h+='<td>'+ta(o.created_at)+'</td></tr>';
  });
  return h+'</tbody></table>';
}

/* ===== MAIN REFRESH ===== */
async function refresh(){
  const[state,stats,positions,markets,pnl,logs,orders]=await Promise.all([
    f('/api/state'),f('/api/stats'),f('/api/positions'),
    f('/api/markets'),f('/api/daily_pnl'),f('/api/logs'),f('/api/orders')]);

  if(state){
    const h=state.is_halted===1;
    document.getElementById('statusDot').className='sys-dot'+(h?' red':'');
    document.getElementById('statusText').textContent=h?'HALTED':'ACTIVE';

    // Mode badge
    const mb=document.getElementById('modeBadge');
    if(state.dry_run){mb.textContent='DRY RUN';mb.className='mode-tag mode-dry'}
    else{mb.textContent='LIVE';mb.className='mode-tag mode-live'}

    document.getElementById('mBalance').textContent='$'+(state.balance||0).toFixed(2);
    document.getElementById('mBalanceSub').textContent='Last scan: '+ta(state.last_scan_at);

    const dp=state.daily_pnl||0, dpP=state.balance?(dp/state.balance*100):0;
    document.getElementById('mDaily').textContent=ps(dp)+'$'+Math.abs(dp).toFixed(2);
    document.getElementById('mDaily').className='metric-val '+pc(dp);
    document.getElementById('mDailySub').textContent=ps(dpP)+dpP.toFixed(2)+'%';

    const wp=state.weekly_pnl||0, wpP=state.balance?(wp/state.balance*100):0;
    document.getElementById('mWeekly').textContent=ps(wp)+'$'+Math.abs(wp).toFixed(2);
    document.getElementById('mWeekly').className='metric-val '+pc(wp);
    document.getElementById('mWeeklySub').textContent=ps(wpP)+wpP.toFixed(2)+'%';
  }

  if(stats){
    const tp=stats.total_pnl||0;
    document.getElementById('mTotalPnl').textContent=ps(tp)+'$'+Math.abs(tp).toFixed(2);
    document.getElementById('mTotalPnl').className='metric-val '+pc(tp);
    document.getElementById('mTotalSub').textContent=stats.total_trades+' trades';

    const wr=stats.total_trades>0?(stats.wins/stats.total_trades*100):0;
    document.getElementById('mWinRate').textContent=wr.toFixed(0)+'%';
    document.getElementById('mWinSub').textContent=stats.wins+'W / '+stats.losses+'L';

    document.getElementById('mOpenPos').textContent=stats.open_positions;
    document.getElementById('mOpenSub').textContent='$'+(stats.open_value||0).toFixed(2)+' deployed';
    document.getElementById('openBadge').textContent=stats.open_positions;
    document.getElementById('openBadge2').textContent=stats.open_positions;
    document.getElementById('tradeBadge').textContent=stats.total_trades;
    document.getElementById('tradeBadge2').textContent=stats.total_trades;
  }

  if(positions){
    const open=positions.filter(p=>p.status==='open');
    const closed=positions.filter(p=>p.status!=='open');
    const oh=renderOpenPositions(open);
    const ch=renderClosedPositions(closed);
    document.getElementById('openBody').innerHTML=oh;
    document.getElementById('openBodyFull').innerHTML=oh;
    document.getElementById('tradeBody').innerHTML=ch;
    document.getElementById('tradeBodyFull').innerHTML=ch;
  }

  if(markets&&markets.length>0){
    const cnt=markets.length;
    document.getElementById('mktBadge').textContent=cnt;
    document.getElementById('mktBadge2').textContent=cnt;
    document.getElementById('mMarkets').textContent=cnt;
    const mh=renderMarkets(markets);
    document.getElementById('mktBody').innerHTML=mh;
    document.getElementById('mktBodyFull').innerHTML=mh;
  }

  if(orders){
    document.getElementById('orderBadge').textContent=orders.length;
    document.getElementById('orderBody').innerHTML=renderOrders(orders);
  }

  if(pnl&&pnl.length>0){
    const mx=Math.max(...pnl.map(p=>Math.abs(p.total_pnl||0)),1);
    let h='<div class="pnl-bars">';
    pnl.slice().reverse().forEach(p=>{
      const v=p.total_pnl||0,pct=Math.abs(v)/mx*100;
      h+='<div class="pnl-row"><span class="pnl-date">'+(p.date||'--')+'</span>';
      h+='<div class="pnl-track"><div class="pnl-fill '+(v>=0?'pnl-pos':'pnl-neg')+'" style="width:'+pct+'%"></div></div>';
      h+='<span class="pnl-val '+pc(v)+'">'+ps(v)+'$'+Math.abs(v).toFixed(2)+'</span></div>';
    });
    h+='</div>';
    document.getElementById('pnlBody').innerHTML=h;
  }

  if(logs&&logs.lines){
    const lh=renderLogs(logs.lines);
    document.getElementById('logBody').innerHTML=lh;
    document.getElementById('logBodyFull').innerHTML=lh;
    const lv=document.getElementById('logBody');lv.scrollTop=lv.scrollHeight;
    const lv2=document.getElementById('logBodyFull');lv2.scrollTop=lv2.scrollHeight;
  }

  countdown=30;
}

refresh();
setInterval(refresh,30000);
setInterval(()=>{countdown=Math.max(0,countdown-1);
  document.getElementById('refreshTimer').textContent=countdown+'s'},1000);
</script>
</body>
</html>"""

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PolyBot Dashboard")
    parser.add_argument("--port", type=int, default=5050)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()

    print(f"[Dashboard] Starting at http://{args.host}:{args.port}")
    print(f"[Dashboard] DB: {DB_PATH}")
    app.run(host=args.host, port=args.port, debug=False)
