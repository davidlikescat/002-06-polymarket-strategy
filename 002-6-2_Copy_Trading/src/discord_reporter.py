"""Discord webhook reporter for Copy Trading Bot."""

import requests


class DiscordReporter:
    def __init__(self, webhook_url: str = ""):
        self.webhook_url = webhook_url

    def send(self, content: str):
        if not self.webhook_url:
            print(f"[Discord] {content}")
            return
        try:
            requests.post(self.webhook_url, json={"content": content}, timeout=10)
        except Exception as e:
            print(f"[Discord] Webhook error: {e}")
            print(f"[Discord] {content}")

    def copy_alert(self, wallet: str, market: str, side: str,
                   price: float, size: float, cost: float):
        emoji = "\U0001f7e2" if side == "BUY" else "\U0001f534"
        self.send(
            f"{emoji} **COPY {side}**\n"
            f"Source: `{wallet[:10]}...`\n"
            f"Market: {market}\n"
            f"Price: {price:.4f} | Size: {size:.1f} | Cost: ${cost:.2f}"
        )

    def risk_alert(self, reason: str):
        self.send(f"\u26a0\ufe0f **RISK ALERT**\n{reason}")

    def pnl_summary(self, daily: float, weekly: float, open_count: int,
                    total_balance: float):
        self.send(
            f"\U0001f4ca **Daily Summary**\n"
            f"Daily P&L: ${daily:+.2f}\n"
            f"Weekly P&L: ${weekly:+.2f}\n"
            f"Open Positions: {open_count}\n"
            f"Balance: ${total_balance:.2f}"
        )

    def wallet_update(self, action: str, address: str, nickname: str, score: int):
        emoji = "\u2795" if action == "ADD" else "\u2796"
        self.send(
            f"{emoji} **Wallet {action}**\n"
            f"`{address[:10]}...` ({nickname}) | Score: {score}"
        )
