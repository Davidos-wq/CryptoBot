import asyncio
from collections import deque
from dataclasses import dataclass, field
import time


@dataclass
class CoinState:
    symbol: str

    price: float = 0.0
    change: float | None = None
    high_24h: float | None = None
    low_24h: float | None = None
    volume_usdt: float | None = None
    updated_at: float = field(default_factory=time.time)

    history: deque[tuple[float, float]] = field(
        default_factory=lambda: deque(maxlen=360)
    )


    def update(self, data: dict, record_history_every: float = 10.0) -> None:
        now = time.time()
        self.price = data["last"]
        self.change = data.get("percentage")
        self.high_24h = data.get("high")
        self.low_24h = data.get("low")
        self.volume_usdt = data.get("quoteVolume")
        self.updated_at = now

        if not self.history or (now - self.history[-1][0]) >= record_history_every:
            self.history.append((now, self.price))

    def get_change_percent(self, seconds_ago: float) -> float | None:
        if not self.history:
            return None
        
        target_time = time.time() - seconds_ago

        for old_time,old_price in self.history:
            if old_time >= target_time and old_price > 0:
                return ((self.price - old_price) / old_price) * 100

        return None
    

PRICE_CACHE: dict[str, float] = {}
COINSTATE_CACHE: dict[str,CoinState] = {}
CANDLES_TTL: int = 300 
_candles_cache: dict[tuple[str, str], tuple[float, list]] = {}
_locks: dict[tuple[str, str], asyncio.Lock] = {}

watch_koin:str = None
