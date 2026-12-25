"""Find your private chat ID locally without automatically authorizing it."""
import asyncio
import secrets

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from app.settings import load_telegram_token


async def main() -> None:
    token = load_telegram_token()
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env.")
    code = secrets.token_hex(6)
    async with Bot(token).context() as bot:
        me = await bot.me()
        print("The verification code goes in Telegram only. Wait for the numeric ID before editing .env.")
        print(f"Send this text in a private chat with @{me.username} within 90 seconds: {code}")
        for _ in range(9):
            updates = await bot.get_updates(timeout=10, allowed_updates=["message"])
            for update in updates:
                msg = update.message
                if (msg and msg.chat.type == "private" and msg.from_user
                        and msg.from_user.id == msg.chat.id and msg.text == code):
                    print(f"TELEGRAM_CHAT_ID={msg.chat.id}")
                    return
            if updates:
                await asyncio.sleep(10)
    raise SystemExit("No matching message. Check that polling is stopped and try again.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except TelegramAPIError as exc:
        raise SystemExit(f"Telegram setup failed ({type(exc).__name__}). Check token and polling.") from None
