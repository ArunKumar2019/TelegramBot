import asyncio
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message

from app.market.registry import INDEX_REGISTRY
from app.market.scheduler import MarketScheduler

IST = ZoneInfo("Asia/Kolkata")


def build_dispatcher(chat_id: int, scheduler: MarketScheduler) -> Dispatcher:
    dp = Dispatcher()
    dp.message.filter(
        F.chat.type == "private", F.chat.id == chat_id, F.from_user.id == chat_id
    )

    @dp.message(Command("start"))
    async def start(message: Message) -> None:
        await message.answer(
            "Connected to the index options alert bot. Market data is simulated. "
            "Use /status to check the latest snapshots."
        )

    @dp.message(Command("status"))
    async def status(message: Message) -> None:
        lines = [
            "Bot online | MOCK MARKET DATA",
            f"Refresh interval: {scheduler.interval_seconds // 60} min",
            "Last saved snapshots (IST)",
        ]
        for code in INDEX_REGISTRY:
            saved = scheduler.last_saved.get(code)
            stamp = saved.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S") if saved else "waiting"
            lines.append(f"{code}: {stamp}")
        await message.answer("\n".join(lines))

    return dp


async def run_with_telegram(bot: Bot, chat_id: int, scheduler: MarketScheduler) -> None:
    dp = build_dispatcher(chat_id, scheduler)
    await bot.me()  # Validate credentials before starting the scheduler.
    tasks = [
        asyncio.create_task(dp.start_polling(
            bot, allowed_updates=["message"], close_bot_session=False,
            handle_as_tasks=False,
        )),
        asyncio.create_task(scheduler.run_forever()),
    ]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
