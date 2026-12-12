import asyncio

PRICE_CACHE: dict[str, float] = {}
CANDLES_TTL: int = 300 
_candles_cache: dict[tuple[str, str], tuple[float, list]] = {}
_locks: dict[tuple[str, str], asyncio.Lock] = {}
