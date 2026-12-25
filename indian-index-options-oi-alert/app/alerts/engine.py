from datetime import datetime, timedelta
from typing import Dict, Iterable, Optional
from zoneinfo import ZoneInfo

from app.alerts.rules import AlertRule, Metric, Operator
from app.bot.sender import AlertSender, DeliveryError
from app.market.models import MarketSnapshot

IST = ZoneInfo("Asia/Kolkata")


class AlertEngine:
    def __init__(self, sender: AlertSender, chat_id: int) -> None:
        self.sender = sender
        self.chat_id = chat_id
        self.last_fired: Dict[str, datetime] = {}

    async def evaluate(
        self,
        snapshot: MarketSnapshot,
        rules: Iterable[AlertRule],
    ) -> None:
        for rule in rules:
            if rule.index_code != snapshot.index_code:
                continue
            if rule.expiry and rule.expiry != snapshot.expiry.isoformat():
                continue

            value = self._get_value(rule, snapshot)
            if value is None or not self._matches(rule, value):
                continue

            now = snapshot.timestamp
            last_time = self.last_fired.get(rule.rule_id)
            if last_time and now - last_time < timedelta(
                minutes=rule.cooldown_minutes
            ):
                continue

            try:
                await self.sender.send_message(
                    self.chat_id,
                    self._format_message(rule, value, snapshot),
                )
            except DeliveryError:
                # Leave the rule eligible and keep processing other alerts.
                continue
            self.last_fired[rule.rule_id] = now

    @staticmethod
    def _get_value(
        rule: AlertRule,
        snapshot: MarketSnapshot,
    ) -> Optional[float]:
        if rule.metric == Metric.PCR:
            return snapshot.pcr()

        quote = next(
            (
                item
                for item in snapshot.options
                if item.strike == rule.strike and item.side == rule.side
            ),
            None,
        )
        if quote is None:
            return None

        if rule.metric == Metric.OI:
            return float(quote.open_interest)
        if rule.metric == Metric.LTP:
            return quote.last_price
        return None

    @staticmethod
    def _matches(rule: AlertRule, value: float) -> bool:
        if rule.operator == Operator.GT:
            return value > rule.threshold
        if rule.operator == Operator.LT:
            return value < rule.threshold
        return False

    @staticmethod
    def _format_message(
        rule: AlertRule,
        value: float,
        snapshot: MarketSnapshot,
    ) -> str:
        label = rule.metric.value.upper()
        contract = rule.index_code
        if rule.strike is not None and rule.side is not None:
            contract += f" | {rule.strike} {rule.side.value}"

        timestamp = snapshot.timestamp.astimezone(IST).strftime("%I:%M %p IST")
        return (
            f"{contract} | {label} {rule.operator.value} {_number(rule.threshold)} | "
            f"Current: {_number(value)} | {timestamp} | Expiry: {snapshot.expiry}"
        )


def _number(value: float) -> str:
    """Group digits in lakhs and crores without scientific notation."""
    from decimal import Decimal

    whole, _, fraction = format(Decimal(str(abs(value))), "f").partition(".")
    groups = [whole[-3:]]
    prefix = whole[:-3]
    while prefix:
        groups.append(prefix[-2:])
        prefix = prefix[:-2]
    fraction = fraction.rstrip("0")
    sign = "-" if value < 0 else ""
    return sign + ",".join(reversed(groups)) + ("." + fraction if fraction else "")
