"""
Simple WebSocket server on port 8001 for dashboard.
"""
import asyncio
import websockets
import json
from loguru import logger
from core.health_monitor import health_monitor
from core.pocket_manager import pocket_manager
from agents.signal_engine import forex_signal_engine
from agents.binary_signal_eng import binary_signal_engine
from signals.formatter import format_for_dashboard
from core.stream_controller import stream_controller

clients = set()

def get_payload():
    now = datetime.now(timezone.utc)
    health = health_monitor.get_system_health()
    forex_state = pocket_manager.get_state("FOREX")
    binary_state = pocket_manager.get_state("BINARY")
    forex_signals = [format_for_dashboard(sig) for sig in forex_signal_engine.get_active_signals()]
    binary_signals = [format_for_dashboard(sig) for sig in binary_signal_engine.get_active_signals()]
    streams = {
        "FOREX": stream_controller.forex_enabled,
        "BINARY": stream_controller.binary_enabled,
        "DAY": stream_controller.day_enabled,
        "SWING": stream_controller.swing_enabled,
        "BINARY_5M": stream_controller.binary_5m_enabled,
        "BINARY_10M": stream_controller.binary_10m_enabled,
    }
    briefing = pocket_manager.generate_daily_briefing()
    return {
        "timestamp": now.isoformat(),
        "health": health,
        "accounts": {"FOREX": forex_state, "BINARY": binary_state},
        "signals": {"FOREX": forex_signals, "BINARY": binary_signals},
        "streams": streams,
        "briefing": briefing,
    }

async def handler(websocket):
    clients.add(websocket)
    logger.info(f"WS client connected, total {len(clients)}")
    try:
        while True:
            payload = get_payload()
            await websocket.send(json.dumps(payload, default=str))
            await asyncio.sleep(1)
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        clients.remove(websocket)
        logger.info(f"WS client disconnected, remaining {len(clients)}")

async def main():
    async with websockets.serve(handler, "0.0.0.0", 8001):
        logger.info("WebSocket server started on port 8001")
        await asyncio.Future()  # run forever

if __name__ == "__main__":
    asyncio.run(main())
