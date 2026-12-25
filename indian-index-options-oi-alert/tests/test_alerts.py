from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock

import pytest

from app.alerts.engine import AlertEngine
from app.alerts.rules import AlertRule, Metric, Operator
from app.market.models import MarketSnapshot, OptionQuote, OptionSide


@pytest.fixture
def snapshot():
    return MarketSnapshot(
        "NIFTY", date(2026, 12, 29), datetime(2026, 12, 24, 5, tzinfo=timezone.utc),
        25000, [
            OptionQuote(25000, OptionSide.CE, 1200000, 0, 151.25, 100, 12),
            OptionQuote(25000, OptionSide.PE, 1800000, 0, 130, 100, 12),
        ],
    )


@pytest.mark.asyncio
async def test_failed_send_retries_and_cooldown_expires(snapshot):
    sender = AsyncMock()
    sender.send_message.side_effect = [ConnectionError(), None, None]
    engine = AlertEngine(sender, 42)
    rule = AlertRule("oi", "NIFTY", Metric.OI, Operator.GT, 1000000, 25000, OptionSide.CE)
    with pytest.raises(ConnectionError):
        await engine.evaluate(snapshot, [rule])
    for minute in (0, 19, 20):
        await engine.evaluate(
            replace(snapshot, timestamp=snapshot.timestamp + timedelta(minutes=minute)), [rule]
        )
    assert sender.send_message.await_count == 3
    assert sender.send_message.await_args_list[1].args == (
        42, "NIFTY | 25000 CE | OI > 10,00,000 | Current: 12,00,000 | 10:30 AM IST | Expiry: 2026-12-29"
    )


@pytest.mark.asyncio
async def test_thresholds_and_filters(snapshot):
    sender = AsyncMock()
    engine = AlertEngine(sender, 42)
    rule = AlertRule("ratio", "NIFTY", Metric.PCR, Operator.LT, 1.6)
    await engine.evaluate(snapshot, [
        replace(rule, threshold=1.5), replace(rule, expiry="2027-01-01"),
        replace(rule, index_code="BANKNIFTY"),
    ])
    sender.send_message.assert_not_awaited()
    await engine.evaluate(snapshot, [rule])
    assert sender.send_message.await_args.args[1].startswith("NIFTY | PCR < 1.6 | Current: 1.5")
    await engine.evaluate(snapshot, [
        AlertRule("price", "NIFTY", Metric.LTP, Operator.GT, 150, 25000, OptionSide.CE)
    ])
    assert "Current: 151.25" in sender.send_message.await_args.args[1]
