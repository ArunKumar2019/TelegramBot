from unittest.mock import AsyncMock, patch

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.methods import SendMessage
from aiogram.types import Update

from app.alerts.engine import AlertEngine
from app.alerts.rules import AlertRule, Metric, Operator
from app.bot.commands import build_dispatcher
from app.bot.sender import DeliveryError, TelegramAlertSender
from app.market.mock_provider import MockMarketDataProvider
from app.market.registry import INDEX_REGISTRY
from app.market.scheduler import MarketScheduler
from app.settings import load_settings


def test_telegram_settings(monkeypatch):
    monkeypatch.setenv("TELEGRAM_ENABLED", "false")
    assert not load_settings().telegram_enabled
    monkeypatch.setenv("TELEGRAM_ENABLED", "true")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN"):
        load_settings()
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "-42")
    with pytest.raises(ValueError, match="TELEGRAM_CHAT_ID"):
        load_settings()
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    settings = load_settings()
    assert settings.telegram_chat_id == 42
    assert "123:fake" not in repr(settings)


@pytest.mark.asyncio
async def test_private_commands():
    scheduler = MarketScheduler(MockMarketDataProvider(), AsyncMock(), 1, AsyncMock(), [])
    dp = build_dispatcher(42, scheduler)
    async with Bot("123:fake").context() as bot:
        with patch.object(Bot, "__call__", new_callable=AsyncMock) as send:
            async def command(text, chat_id=42, user=42, kind="private"):
                update = Update.model_validate({
                    "update_id": 1,
                    "message": {
                        "message_id": 1, "date": 1700000000, "text": text,
                        "chat": {"id": chat_id, "type": kind},
                        "from": {"id": user, "is_bot": False, "first_name": "Tester"},
                    },
                })
                await dp.feed_update(bot, update)

            await command("/status", 99, 99)
            await command("/start", 42, 99)
            await command("/status", 42, 42, "group")
            send.assert_not_awaited()
            await command("/start")
            assert "simulated" in send.await_args.args[0].text
            await command("/status")
            assert "BANKNIFTY: waiting" in send.await_args.args[0].text
            assert send.await_count == 2


@pytest.mark.asyncio
async def test_delivery_failure_does_not_block_next_rule_or_start_cooldown():
    provider = MockMarketDataProvider()
    index = INDEX_REGISTRY["NIFTY"]
    snapshot = await provider.get_snapshot(index, (await provider.get_expiries(index))[0])
    bot = AsyncMock()
    bot.send_message.side_effect = [
        TelegramForbiddenError(method=SendMessage(chat_id=42, text="test"), message="blocked"),
        None, None,
    ]
    engine = AlertEngine(TelegramAlertSender(bot), 42)
    rules = [AlertRule(key, "NIFTY", Metric.PCR, Operator.GT, 0) for key in ("a", "b")]
    await engine.evaluate(snapshot, rules)
    assert set(engine.last_fired) == {"b"}
    await engine.evaluate(snapshot, rules)
    await engine.evaluate(snapshot, rules)
    assert bot.send_message.await_count == 3
    assert bot.send_message.await_args.kwargs["chat_id"] == 42
    assert bot.send_message.await_args.kwargs["text"].startswith("[MOCK MARKET DATA]")


@pytest.mark.asyncio
async def test_rate_limit():
    bot = AsyncMock()
    bot.send_message.side_effect = TelegramRetryAfter(
        method=SendMessage(chat_id=42, text="test"), message="wait", retry_after=60
    )
    sender = TelegramAlertSender(bot)
    for _ in range(2):
        with pytest.raises(DeliveryError):
            await sender.send_message(42, "demo")
    bot.send_message.assert_awaited_once()


@pytest.mark.asyncio
async def test_setup_only_matches_private_code(monkeypatch, capsys):
    from app.bot.chat_id import main

    monkeypatch.setenv("TELEGRAM_ENABLED", "true")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "invalid-code")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake")

    def update(chat_id, text, kind="private"):
        return Update.model_validate({
            "update_id": 1,
            "message": {
                "message_id": 1, "date": 1700000000, "text": text,
                "chat": {"id": chat_id, "type": kind},
                "from": {"id": chat_id, "is_bot": False, "first_name": "Tester"},
            },
        })

    with patch("app.bot.chat_id.secrets.token_hex", return_value="challenge"), \
            patch.object(Bot, "me") as me, patch.object(Bot, "get_updates") as updates:
        me.return_value.username = "demo_bot"
        updates.return_value = [
            update(1, "challenge", "group"), update(2, "wrong"), update(42, "challenge")
        ]
        await main()
    assert capsys.readouterr().out.endswith("TELEGRAM_CHAT_ID=42\n")
