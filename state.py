import asyncio
import ccxt.pro as ccxt

PRICE_CACHE: dict[str, float] = {}
CANDLES_TTL: int = 300 
_candles_cache: dict[tuple[str, str], tuple[float, list]] = {}
_locks: dict[tuple[str, str], asyncio.Lock] = {}

_exchange: ccxt.Exchange | None = None


def get_exchange() -> ccxt.Exchange:
    global _exchange
    if _exchange is None:
        _exchange = ccxt.binance()
    return _exchange


async def close_exchange() -> None:
    global _exchange
    if _exchange is not None:
        await _exchange.close()
        _exchange = None
