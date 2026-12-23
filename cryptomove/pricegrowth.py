import asyncio
import time
import ccxt.pro as ccxt
from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
import logging

from state import PRICE_CACHE, CANDLES_TTL, _candles_cache, _locks

crpto_growth_router = Router()


async def get_candles(pair: str, exchange: ccxt.Exchange, timeframe: str = "1d", limit: int = 100) -> list:
    key = (pair, timeframe)

    cached = _candles_cache.get(key)
    if cached and time.monotonic() - cached[0] < CANDLES_TTL:
        return cached[1]

    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        cached = _candles_cache.get(key)
        if cached and time.monotonic() - cached[0] < CANDLES_TTL:
            return cached[1]

        candles = await exchange.fetch_ohlcv(pair, timeframe=timeframe, limit=limit)
        _candles_cache[key] = (time.monotonic(), candles)
        return candles


def check_split(pair: str) -> bool:
    parts = pair.upper().split("/")
    return len(parts) == 2 and all(parts)


def normalize_pair(raw: str | None) -> str:
    coin = (raw or "BTC").strip().upper().replace(" ", "")
    return coin if "/" in coin else f"{coin}/USDT"


def to_usdt_market(pair: str) -> tuple[str, bool]:
    base, quote = pair.split("/")
    if base == "USDT" and quote != "USDT":
        return f"{quote}/USDT", True
    return pair, False


async def fetch_price(pair: str, exchange: ccxt.Exchange) -> float | None:
    cached = PRICE_CACHE.get(pair)
    if cached is not None:
        return cached

    ticker = await exchange.fetch_ticker(pair)
    return ticker.get("last")


def format_price(price: float) -> str:
    if price >= 1:
        return f"{price:,.2f}"
    return f"{price:.8f}".rstrip("0").rstrip(".")


def calc_rsi(closes: list[float], period: int = 14) -> float:
    gains, losses = [], []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)


def sma(values: list[float], period: int) -> float:
    return sum(values[-period:]) / period


@crpto_growth_router.message(Command("get_price"))
async def get_signal(message: Message, command: CommandObject, exchange: ccxt.Exchange) -> None:
    pair = normalize_pair(command.args)

    if not check_split(pair):
        await message.answer("Неправильний формат пари. Приклад: /get_price BTC або /get_price ETH/USDT")
        return

    market, invert = to_usdt_market(pair)

    try:
        price = await fetch_price(market, exchange)
    except ccxt.BadSymbol:
        await message.answer(f"Пари {pair} не існує на біржі.")
        return
    except Exception as e:
        await message.answer(f"Помилка біржі: {e}")
        return

    if not price:
        await message.answer(f"Не вдалося отримати ціну для {pair}.")
        return

    if invert:
        price = 1 / price

    await message.answer(f"💰 Ціна <b>{pair}</b>: <code>{format_price(price)}</code>", parse_mode="HTML")


@crpto_growth_router.message(Command("movement_of_coin"))
async def predict_cryptomove(message: Message, command: CommandObject, exchange: ccxt.Exchange) -> None:
    pair = normalize_pair(command.args)

    if not check_split(pair):
        await message.answer("Неправильний формат пари. Приклад: /movement_of_coin SOL")
        return

    try:
        daily_candles = await get_candles(pair, exchange)
    except ccxt.BadSymbol:
        await message.answer(f"Пари {pair} не існує на біржі.")
        return
    except Exception as e:
        logging.warning(f"Помилка WebSocket: {e}. Перепідключення через 3 сек...")
        return

    if len(daily_candles) < 51:
        await message.answer("Монета є відносно новою для аналізу")
        return

    closes = [c[4] for c in daily_candles]

    rsi = calc_rsi(closes)
    sma_fast = sma(closes, 20)
    sma_slow = sma(closes, 50)
    price = closes[-1]

    score = 0
    if rsi < 30:
        score += 1
    elif rsi > 70:
        score -= 1

    if sma_fast > sma_slow:
        score += 1
    else:
        score -= 1

    if score >= 1:
        verdict = "🟢 Купувати"
    elif score <= -1:
        verdict = "🔴 Продавати"
    else:
        verdict = "🟡 Тримати"

    await message.answer(
        f"📊 <b>{pair}</b>\n"
        f"Ціна: <code>{format_price(price)}</code>\n"
        f"RSI(14): <code>{rsi:.1f}</code>\n"
        f"SMA20: <code>{format_price(sma_fast)}</code> | SMA50: <code>{format_price(sma_slow)}</code>\n\n"
        f"{verdict}",
        parse_mode="HTML"
    )




