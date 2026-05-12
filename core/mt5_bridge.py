import logging
from typing import Optional, Dict
from datetime import datetime
from dataclasses import dataclass
from enum import Enum
from mt5linux import MetaTrader5

logger = logging.getLogger(__name__)

class StreamType(Enum):
    REAL = "REAL"
    OTC = "OTC"

@dataclass(frozen=True)
class PriceData:
    symbol: str
    raw_symbol: str
    bid: float
    ask: float
    spread: float
    time: str
    stream: StreamType

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol,
            "raw_symbol": self.raw_symbol,
            "bid": self.bid,
            "ask": self.ask,
            "spread": self.spread,
            "time": self.time,
            "stream": self.stream.value,
        }

REAL_PAIRS = [
    "EURUSD", "GBPUSD", "USDJPY", "AUDUSD",
    "USDCAD", "USDCHF", "NZDUSD", "EURJPY",
    "GBPJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"
]

OTC_PAIRS = [f"{p}_otc" for p in REAL_PAIRS]

class StreamCache:
    def __init__(self, stream: StreamType):
        self.stream = stream
        self._cache: Dict[str, PriceData] = {}

    def set(self, symbol: str, data: PriceData):
        if data.stream != self.stream:
            raise ValueError(
                f"Stream violation: attempted to store "
                f"{data.stream.value} data in {self.stream.value} cache"
            )
        self._cache[symbol] = data

    def get(self, symbol: str) -> Optional[PriceData]:
        return self._cache.get(symbol)

    def get_all(self) -> Dict[str, PriceData]:
        return dict(self._cache)

    def is_stale(self, symbol: str, timeout: int = 30) -> bool:
        data = self._cache.get(symbol)
        if not data:
            return True
        delta = (
            datetime.now() -
            datetime.fromisoformat(data.time)
        ).total_seconds()
        return delta > timeout

    def clear(self):
        self._cache.clear()

    def size(self) -> int:
        return len(self._cache)


class MT5Bridge:
    def __init__(self, host: str = "localhost", port: int = 18812):
        self.host = host
        self.port = port
        self.mt5: Optional[MetaTrader5] = None
        self.connected = False
        self._real_cache = StreamCache(StreamType.REAL)
        self._otc_cache = StreamCache(StreamType.OTC)

    def connect(self) -> bool:
        try:
            self.mt5 = MetaTrader5(host=self.host, port=self.port)
            if self.mt5.initialize():
                self.connected = True
                self._enable_all_symbols()
                logger.info("MT5 bridge connected")
                return True
            logger.error("MT5 initialize failed")
            return False
        except Exception as e:
            logger.error(f"MT5 connect error: {e}")
            return False

    def _enable_all_symbols(self):
        for symbol in REAL_PAIRS:
            self.mt5.symbol_select(symbol, True)
        for symbol in OTC_PAIRS:
            self.mt5.symbol_select(symbol, True)
        logger.info(f"All symbols enabled: {len(REAL_PAIRS)} REAL + {len(OTC_PAIRS)} OTC")

    def disconnect(self):
        if self.mt5:
            self.mt5.shutdown()
            self.connected = False
            self._real_cache.clear()
            self._otc_cache.clear()
            logger.info("MT5 bridge disconnected")

    def _fetch_tick(self, raw_symbol: str, stream: StreamType) -> Optional[PriceData]:
        if stream == StreamType.REAL and "_otc" in raw_symbol:
            raise ValueError(
                f"Stream violation: {raw_symbol} is OTC "
                f"but requested as REAL"
            )
        if stream == StreamType.OTC and "_otc" not in raw_symbol:
            raise ValueError(
                f"Stream violation: {raw_symbol} is REAL "
                f"but requested as OTC"
            )
        if not self.connected:
            return None
        try:
            tick = self.mt5.symbol_info_tick(raw_symbol)
            if not tick:
                return None
            clean = raw_symbol.replace("_otc", "")
            data = PriceData(
                symbol=clean,
                raw_symbol=raw_symbol,
                bid=tick.bid,
                ask=tick.ask,
                spread=round(tick.ask - tick.bid, 5),
                time=datetime.fromtimestamp(tick.time).isoformat(),
                stream=stream,
            )
            if stream == StreamType.REAL:
                self._real_cache.set(raw_symbol, data)
            else:
                self._otc_cache.set(raw_symbol, data)
            return data
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"_fetch_tick error {raw_symbol}: {e}")
            return None

    def get_real_tick(self, symbol: str) -> Optional[PriceData]:
        if "_otc" in symbol:
            raise ValueError(
                f"Stream violation: {symbol} is OTC "
                f"but requested as REAL. Use get_otc_tick() instead."
            )
        return self._fetch_tick(symbol, StreamType.REAL)

    def get_all_real_ticks(self) -> Dict[str, PriceData]:
        ticks = {}
        for symbol in REAL_PAIRS:
            tick = self.get_real_tick(symbol)
            if tick:
                ticks[symbol] = tick
        return ticks

    def get_real_rates(self, symbol: str, timeframe: int, count: int = 100):
        if "_otc" in symbol:
            raise ValueError(f"Stream violation: use get_otc_rates for {symbol}")
        if not self.connected:
            return None
        try:
            return self.mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
        except Exception as e:
            logger.error(f"get_real_rates error {symbol}: {e}")
            return None

    def is_real_stale(self, symbol: str, timeout: int = 30) -> bool:
        return self._real_cache.is_stale(symbol, timeout)

    def get_otc_tick(self, symbol: str) -> Optional[PriceData]:
        raw = symbol if "_otc" in symbol else f"{symbol}_otc"
        return self._fetch_tick(raw, StreamType.OTC)

    def get_all_otc_ticks(self) -> Dict[str, PriceData]:
        ticks = {}
        for symbol in OTC_PAIRS:
            clean = symbol.replace("_otc", "")
            tick = self.get_otc_tick(clean)
            if tick:
                ticks[clean] = tick
        return ticks

    def get_otc_rates(self, symbol: str, timeframe: int, count: int = 100):
        raw = symbol if "_otc" in symbol else f"{symbol}_otc"
        if not self.connected:
            return None
        try:
            return self.mt5.copy_rates_from_pos(raw, timeframe, 0, count)
        except Exception as e:
            logger.error(f"get_otc_rates error {raw}: {e}")
            return None

    def is_otc_stale(self, symbol: str, timeout: int = 30) -> bool:
        raw = symbol if "_otc" in symbol else f"{symbol}_otc"
        return self._otc_cache.is_stale(raw, timeout)

    def health_check(self) -> dict:
        return {
            "connected": self.connected,
            "host": self.host,
            "port": self.port,
            "real_cache_size": self._real_cache.size(),
            "otc_cache_size": self._otc_cache.size(),
            "timestamp": datetime.now().isoformat()
        }

mt5_bridge = MT5Bridge()
