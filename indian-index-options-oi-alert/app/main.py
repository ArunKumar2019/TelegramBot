import asyncio
import logging

from aiogram import Bot

from app.bot.commands import run_with_telegram
from app.market.mock_provider import MockMarketDataProvider
from app.market.scheduler import MarketScheduler
from app.settings import load_settings
from app.storage.snapshots import SnapshotStore
from app.alerts.engine import AlertEngine
from app.alerts.rules import AlertRule, Metric, Operator
from app.bot.sender import MockAlertSender, TelegramAlertSender
from app.market.models import OptionSide


async def run_bot() -> None:
    settings = load_settings()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    provider = MockMarketDataProvider()
    store = SnapshotStore(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password,
        database=settings.db_name,
    )
    demo_rules = [
        AlertRule(
            rule_id="nifty-pcr-high",
            index_code="NIFTY",
            metric=Metric.PCR,
            operator=Operator.GT,
            threshold=1.05,
        ),
        AlertRule(
            rule_id="nifty-atm-ce-oi-high",
            index_code="NIFTY",
            metric=Metric.OI,
            operator=Operator.GT,
            threshold=1_000_000,
            strike=25_000,
            side=OptionSide.CE,
        ),
        AlertRule(
            rule_id="banknifty-atm-ce-premium-high",
            index_code="BANKNIFTY",
            metric=Metric.LTP,
            operator=Operator.GT,
            threshold=150,
            strike=52_000,
            side=OptionSide.CE,
        ),
    ]

    try:
        await store.initialize()
        bot = Bot(settings.telegram_token) if settings.telegram_enabled else None
        sender = TelegramAlertSender(bot) if bot else MockAlertSender()
        alert_engine = AlertEngine(sender=sender, chat_id=settings.telegram_chat_id)
        scheduler = MarketScheduler(
            provider=provider,
            store=store,
            interval_minutes=settings.refresh_interval_minutes,
            alert_engine=alert_engine,
            alert_rules=demo_rules,
        )
        if bot:
            async with bot.context(auto_close=True):
                await run_with_telegram(bot, settings.telegram_chat_id, scheduler)
        else:
            await scheduler.run_forever()
    finally:
        await store.close()


if __name__ == "__main__":
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        print("Bot stopped.")