"""
QES Dashboard WebSocket Server — Production
Broadcasts signals, account updates, health.
"""
import asyncio
import json
from datetime import datetime, timezone
from loguru import logger
from configs.settings import settings
from core.health_monitor import health_monitor
from core.pocket_manager import pocket_manager
from agents.signal_engine import forex_signal_engine
from agents.binary_signal_eng import binary_signal_engine
from signals.formatter import format_for_dashboard


class DashboardWebSocketServer:
    """Manages WebSocket connections for dashboard."""

    def __init__(self):
        self.clients = set()
        self.port = settings.WEBSOCKET_PORT
        self.update_interval = 1.0  # seconds
        logger.info(f"WebSocket server init | port={self.port}")

    async def register(self, websocket):
        """Add new client."""
        self.clients.add(websocket)
        logger.info(f"Dashboard client connected | total={len(self.clients)}")

    async def unregister(self, websocket):
        """Remove disconnected client."""
        self.clients.remove(websocket)
        logger.debug(f"Dashboard client disconnected | remaining={len(self.clients)}")

    async def broadcast(self, data: dict):
        """Send JSON to all connected clients."""
        if not self.clients:
            return
        message = json.dumps(data, default=str)
        to_remove = []
        for ws in self.clients:
            try:
                await ws.send_text(message)
            except Exception as e:
                logger.warning(f"Send failed: {e}, removing client")
                to_remove.append(ws)

        for ws in to_remove:
            await self.unregister(ws)

    def _prepare_payload(self) -> dict:
        """Build combined payload: health, accounts, signals, briefing."""
        now = datetime.now(timezone.utc)

        # Health monitor
        health = health_monitor.get_system_health()

        # Account state
        forex_state = pocket_manager.get_state("FOREX")
        binary_state = pocket_manager.get_state("BINARY")

        # Active signals
        forex_signals = [
            format_for_dashboard(sig)
            for sig in forex_signal_engine.get_active_signals()
        ]
        binary_signals = [
            format_for_dashboard(sig)
            for sig in binary_signal_engine.get_active_signals()
        ]

        # Stream control
        from core.stream_controller import stream_controller
        streams = {
            "FOREX": stream_controller.forex_enabled,
            "BINARY": stream_controller.binary_enabled,
            "DAY": stream_controller.day_enabled,
            "SWING": stream_controller.swing_enabled,
            "BINARY_5M": stream_controller.binary_5m_enabled,
            "BINARY_10M": stream_controller.binary_10m_enabled,
        }

        # Daily briefing
        briefing = pocket_manager.generate_daily_briefing()

        return {
            "timestamp": now.isoformat(),
            "health": health,
            "accounts": {
                "FOREX": forex_state,
                "BINARY": binary_state,
            },
            "signals": {
                "FOREX": forex_signals,
                "BINARY": binary_signals,
            },
            "streams": streams,
            "briefing": briefing,
        }

    async def run(self):
        """Broadcast loop."""
        logger.info(f"WebSocket broadcast starting on port {self.port}")
        while True:
            try:
                payload = self._prepare_payload()
                await self.broadcast(payload)
            except Exception as e:
                logger.error(f"Broadcast error: {e}")
            await asyncio.sleep(self.update_interval)


# Global instance
ws_server = DashboardWebSocketServer()
