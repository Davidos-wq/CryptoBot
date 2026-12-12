import asyncio
import logging
from contextlib import suppress
from os import getenv
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import CommandStart
from aiogram.types import Message
from dotenv import load_dotenv

from state import PRICE_CACHE, get_exchange, close_exchange
from cryptomove.pricegrowth import crpto_growth_router

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

dp = Dispatcher()


@dp.message(CommandStart())
async def start(message: Message) -> None:
    await message.answer(f"Hi, {message.from_user.full_name} 👋")
    await asyncio.sleep(1)

    await message.answer("Welcome to the CryptoBot!" )


async def stream_all_prices() -> None:
    exchange = get_exchange()
    logging.info("WebSocket потік цін Binance запущено.")

    while True:
        try:
            tickers = await exchange.watch_tickers()
            for symbol, data in tickers.items():
                if symbol.endswith("/USDT") and data.get("last") is not None:
                    PRICE_CACHE[symbol] = data["last"]
                    
        except asyncio.CancelledError:
            logging.warning("Помилка асинхроного режиму")

        except Exception as e:
            logging.warning(f"Помилка WebSocket: {e}. Перепідключення через 3 сек...")
            await asyncio.sleep(3)


async def main() -> None:
    bot = Bot(token=getenv("BOT_TOKEN"))
    dp.include_router(crpto_growth_router)
    bg_task = asyncio.create_task(stream_all_prices())

    try:
        while True:
            try:
                await dp.start_polling(bot)
                break
            except TelegramNetworkError as e:
                logging.error(f"Втрачено з'єднання з Telegram ({e}). Повтор через 5 сек...")
                await asyncio.sleep(5)
    finally:
        bg_task.cancel()
        with suppress(asyncio.CancelledError):
            await bg_task
        await close_exchange()
        await bot.session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())

