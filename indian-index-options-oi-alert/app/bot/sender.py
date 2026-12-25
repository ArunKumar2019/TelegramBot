import asyncio
import logging
from typing import Protocol

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter

logger = logging.getLogger(__name__)


class AlertSender(Protocol):
    async def send_message(self, chat_id: int, text: str) -> None:
        """Send a message to a Telegram chat."""


class MockAlertSender:
    """Print messages instead of contacting Telegram."""

    async def send_message(self, chat_id: int, text: str) -> None:
        print(f"\n--- MOCK TELEGRAM MESSAGE (chat {chat_id}) ---")
        print(text)
        print("--- END MESSAGE ---\n")

class DeliveryError(Exception):
    """The message could not be delivered during this cycle."""


class TelegramAlertSender:
    def __init__(self, bot: Bot) -> None:
        self.bot = bot
        self.retry_at = 0.0

    async def send_message(self, chat_id: int, text: str) -> None:
        loop = asyncio.get_running_loop()
        if loop.time() < self.retry_at:
            raise DeliveryError()
        try:
            await self.bot.send_message(
                chat_id=chat_id, text="[MOCK MARKET DATA]\n" + text, request_timeout=10
            )
        except TelegramRetryAfter as exc:
            self.retry_at = loop.time() + exc.retry_after
            logger.warning("Telegram rate limited alerts for %s seconds", exc.retry_after)
            raise DeliveryError() from None
        except (TelegramAPIError, asyncio.TimeoutError) as exc:
            logger.warning("Telegram alert failed (%s). Check bot access and chat ID.", type(exc).__name__)
            raise DeliveryError() from None
