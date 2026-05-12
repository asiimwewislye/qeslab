import asyncio
from core.mt5_bridge import mt5_bridge
from agents.signal_engine import signal_engine
from agents.binary_signal_eng import binary_signal_engine
from core.strategy_vault import strategy_vault
from signals.telegram_bot import bot
from signals.formatter import format_forex, format_binary
from loguru import logger

class Orchestrator:
    def __init__(self):
        self.active_forex_strats = []
        self.active_binary_strats = []

    def refresh_vault(self):
        self.active_forex_strats = strategy_vault.get_active_strategies("FOREX")
        self.active_binary_strats = strategy_vault.get_active_strategies("BINARY")

    async def handle_tick(self, msg, stream_type):
        pair = msg.get('symbol')
        price = msg.get('bid')
        
        if stream_type == "REAL":
            # Forex Stream
            signal = signal_engine.process_live_data(pair, "H1", price, {"risk": 0.02})
            if signal:
                text = format_forex(signal)
                logger.info(f"FOREX SIGNAL: {pair}")
                # Future: bot.send_signal(text)
                
        elif stream_type == "OTC":
            # Binary Stream (Rapid Fire)
            signals = binary_signal_engine.process_tick(pair, price, self.active_binary_strats)
            for sig in signals:
                text = format_binary(sig)
                logger.info(f"BINARY SIGNAL: {pair} {sig['direction']}")

    async def run_forever(self):
        logger.info("QESLAB Orchestrator Starting...")
        self.refresh_vault()
        
        tasks = [
            mt5_bridge.listen_otc(self.handle_tick),
            mt5_bridge.listen_real(self.handle_tick)
        ]
        await asyncio.gather(*tasks)

orchestrator = Orchestrator()
