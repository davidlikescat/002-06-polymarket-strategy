"""Discord webhook reporter for Polymarket Arbitrage Bot trade notifications."""

from typing import Optional

import requests


class DiscordReporter:
    """Sends formatted trade notifications to a Discord webhook."""

    def __init__(self, webhook_url: str = ""):
        self.webhook_url = webhook_url

    def send(self, content: str):
        """POST content to the Discord webhook. If no URL configured, print to console."""
        if not self.webhook_url:
            print(content)
            return

        try:
            requests.post(
                self.webhook_url,
                json={"content": content},
                timeout=10,
            )
        except Exception as e:
            print(f"[DiscordReporter] Webhook error: {e}")
            print(content)

    # ── Format helpers ──────────────────────────────────────────────

    def format_trade_message(
        self,
        action: str,
        market_title: str,
        type: str,
        size_usdc: float,
        size_pct: float,
        entry_price: float,
        expected_profit: float = 0,
        expected_profit_pct: float = 0,
    ) -> str:
        type_label = "무위험 차익" if type == "A" else "정보 비대칭"
        return (
            f"\U0001f7e2 **{action} 체결**\n"
            f"마켓: {market_title}\n"
            f"유형: {type_label}\n"
            f"사이즈: ${size_usdc:.2f} ({size_pct:.1f}%)\n"
            f"진입가: {entry_price:.4f}\n"
            f"기대 수익: ${expected_profit:.2f} ({expected_profit_pct:.1f}%)"
        )

    def format_close_message(
        self,
        market_title: str,
        reason: str,
        pnl: float,
        pnl_pct: float,
        daily_pnl: float,
        daily_pnl_pct: float,
    ) -> str:
        emoji = "\U0001f7e2" if pnl >= 0 else "\U0001f534"
        reason_map = {
            "stop_loss": "손절",
            "take_profit": "익절",
            "timeout": "타임아웃",
        }
        reason_kr = reason_map.get(reason, reason)
        return (
            f"{emoji} **포지션 종료 — {reason_kr}**\n"
            f"마켓: {market_title}\n"
            f"손익: ${pnl:+.2f} ({pnl_pct:+.1f}%)\n"
            f"일일 손익: ${daily_pnl:+.2f} ({daily_pnl_pct:+.1f}%)"
        )

    def format_hourly_report(
        self,
        daily_pnl: float,
        daily_pnl_pct: float,
        open_positions: int,
        open_value: float,
        trades_today: int,
        wins: int,
        losses: int,
    ) -> str:
        return (
            f"\U0001f4ca **시간별 리포트**\n"
            f"일일 손익: ${daily_pnl:+.2f} ({daily_pnl_pct:+.1f}%)\n"
            f"오픈 포지션: {open_positions}개 (${open_value:.2f})\n"
            f"오늘 거래: {trades_today}건 (승 {wins} / 패 {losses})"
        )

    def format_daily_report(
        self,
        date: str,
        total_pnl: float,
        total_pnl_pct: float,
        total_trades: int,
        win_rate: float,
        best_trade: float,
        worst_trade: float,
        cumulative_pnl: float,
        cumulative_pnl_pct: float,
        balance: float,
    ) -> str:
        return (
            f"\U0001f4c5 **일일 리포트 — {date}**\n"
            f"총 손익: ${total_pnl:+.2f} ({total_pnl_pct:+.1f}%)\n"
            f"거래: {total_trades}건 | 승률: {win_rate:.1f}%\n"
            f"최고: ${best_trade:+.2f} | 최저: ${worst_trade:+.2f}\n"
            f"누적 손익: ${cumulative_pnl:+.2f} ({cumulative_pnl_pct:+.1f}%)\n"
            f"잔고: ${balance:.2f}"
        )

    def format_alert(
        self,
        reason: str,
        daily_pnl: float,
        daily_pnl_pct: float,
        action: str,
        resume: str,
    ) -> str:
        return (
            f"\U000026a0\ufe0f **알림: {reason}**\n"
            f"일일 손익: ${daily_pnl:+.2f} ({daily_pnl_pct:+.1f}%)\n"
            f"조치: {action}\n"
            f"재개: {resume}"
        )

    # ── Convenience methods ─────────────────────────────────────────

    def notify_trade(self, **kwargs):
        """Format a trade message and send it."""
        self.send(self.format_trade_message(**kwargs))

    def notify_close(self, **kwargs):
        """Format a close message and send it."""
        self.send(self.format_close_message(**kwargs))

    def notify_hourly(self, **kwargs):
        """Format an hourly report and send it."""
        self.send(self.format_hourly_report(**kwargs))

    def notify_daily(self, **kwargs):
        """Format a daily report and send it."""
        self.send(self.format_daily_report(**kwargs))

    def notify_alert(self, **kwargs):
        """Format an alert and send it."""
        self.send(self.format_alert(**kwargs))
