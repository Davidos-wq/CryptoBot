import asyncio
import logging
from contextlib import suppress
from os import getenv
from pathlib import Path

import ccxt.pro as ccxt
from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramNetworkError
from aiogram.filters import CommandStart
from aiogram.types import Message
from dotenv import load_dotenv
import functools

from state import PRICE_CACHE,CoinState,COINSTATE_CACHE

from cryptomove.pricegrowth import crpto_growth_router

from typing import Any, Awaitable, Callable

env_path = Path(__file__).resolve().parent / ".env"

dp = Dispatcher()

load_dotenv(dotenv_path=env_path, override=True)

def errors_handle(func:Callable[...,Awaitable[Any]]) -> Callable[...,Awaitable[Any]]:
    @functools.wraps(func)
    async def wrapper(*args:Any,**kwargs:Any) -> Any:
        while True:
            try:
                return await func(*args, **kwargs)

            except TelegramNetworkError as e:
                logging.error(f"Втрачено з'єднання з Telegram ({e}). Повтор через 5 сек...")
                await asyncio.sleep(5)

            except asyncio.CancelledError:
                logging.info(f"Задачу {func.__name__} скасовано.")
                raise

            except Exception as e:
                logging.warning(f"Помилка WebSocket: {e}. Перепідключення через 3 сек...")
                await asyncio.sleep(3)

    return wrapper


@dp.message(CommandStart())
async def start(message: Message) -> None:
    await message.answer(f"Hi, {message.from_user.full_name} 👋")
    await asyncio.sleep(1)

    await message.answer("Welcome to the CryptoBot!" )


async def stream_all_prices(exchange: ccxt.Exchange) -> None:
    logging.info("WebSocket потік цін Binance запущено.")

    while True:
        tickers = await exchange.watch_tickers()
        for symbol, data in tickers.items():

            curent_coinstate = CoinState(symbol)

            if symbol.endswith("/USDT") and data.get("last") is not None:
                PRICE_CACHE[symbol] = data["last"]

                if symbol not in COINSTATE_CACHE:
                    curent_coinstate = CoinState(symbol)
                    curent_coinstate.update(data)

                    COINSTATE_CACHE[symbol] = curent_coinstate

                else:
                    COINSTATE_CACHE[symbol].update(data)


async def track_coin(user_id):
    while True:

        for id,user_info in COINSTATE_CACHE.items():

            

        # if not watch_coin:
        #     await asyncio.sleep(5)
            
        # coin_info = COINSTATE_CACHE.get(watch_coin)

        # if coin_info is not None and coin_info.get_change_percent is not None:
        #     await message.answer(f"Coin Procents:{coin_info}%")

        # await asyncio.sleep(time)



@errors_handle
async def main() -> None:
    bot = Bot(token=getenv("BOT_TOKEN"))
    exchange = ccxt.binance()
    dp["exchange"] = exchange

    dp.include_router(crpto_growth_router)

    price_info = asyncio.create_task(stream_all_prices(exchange))
    coint_state = asyncio.create_task(track_coin(time_send,watch_coin))
    
    try:
        while True:
            await dp.start_polling(bot)
            break
    finally:
        price_info.cancel()
        coint_state.cancel()
        with suppress(asyncio.CancelledError):
            await price_info
        await exchange.close()
        await bot.session.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())

