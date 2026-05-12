"""
QES Forex Signal Engine — Production (Plumbing Only)
Pre-signal gate → correlation guard → expiry → format → deliver.
No LLM logic. Receives strategy signals from vault/researcher.
"""
import uuid
from datetime import datetime, timezone, timedelta
from loguru import logger
from configs.settings import settings
from core.pocket_manager import pocket_manager
from core.risk_engine import risk_engine
from core.correlation_monitor import correlation_monitor
from core.stream_controller import stream_controller


class ForexSignalEngine:
    """Processes, validates, and delivers Forex signals."""

    def __init__(self):
        self.active_signals: dict[str, dict] = {}  # {signal_id: signal}
        self.active_pairs: set[str] = set()        # Pairs with active signals
        self.expiry_map = {
            "M15": settings.SIGNAL_EXPIRY_M15,
            "H1":  settings.SIGNAL_EXPIRY_H1,
            "H4":  settings.SIGNAL_EXPIRY_H4,
            "D1":  settings.SIGNAL_EXPIRY_D1,
        }
        logger.info("ForexSignalEngine init | expiry_map loaded")

    # ── PRE-SIGNAL GATE ─────────────────────────────────
    def _pre_signal_gate(self, signal: dict) -> dict:
        """
        Run pocket manager + risk engine checks before firing.
        Returns {pass: bool, reason: str}
        """
        stream_state = pocket_manager.get_state("FOREX")
        current_time = datetime.now(timezone.utc)

        gate = risk_engine.pre_signal_check(stream_state, "FOREX", current_time)
        if not gate["pass"]:
            logger.warning(f"Signal blocked: {gate['reason']}")
            return gate

        # Single trade risk check
        risk_pct = signal.get("risk_pct", settings.MAX_RISK_PER_TRADE)
        if not risk_engine.check_single_trade_risk(risk_pct):
            return {"pass": False, "reason": "single_trade_risk_exceeded"}

        return {"pass": True, "reason": "ok"}

    # ── CORRELATION CONFLICT GUARD ──────────────────────
    def _correlation_conflict(self, pair: str) -> bool:
        """
        Check if new signal pair correlates >70% with any active signal pair.
        Returns True if blocked.
        """
        if not self.active_pairs:
            return False

        # Build price data dict from active pairs for correlation check
        active_data = {}
        for sig_id, sig in self.active_signals.items():
            p = sig["pair"]
            if hasattr(sig, "price_series"):
                active_data[p] = sig["price_series"]

        if pair in active_data:
            return True  # Already active

        # If we have price data, run correlation check
        if len(active_data) >= 1:
            to_remove = correlation_monitor.check_correlation(active_data)
            if pair in to_remove:
                logger.info(f"Correlation block: {pair} vs active {list(active_data.keys())}")
                return True

        return False

    # ── PROCESS SIGNAL ──────────────────────────────────
    def process_signal(self, signal_data: dict) -> dict | None:
        """
        Main entry point. Receives raw signal from strategy/vault.
        signal_data expects: pair, timeframe, entry, sl, tp, direction,
                              risk_pct, confidence, wr, rr, lot_size
        Returns formatted signal dict or None if blocked.
        """
        # Stream gate
        if not stream_controller.forex_enabled:
            return None

        pair = signal_data["pair"]
        timeframe = signal_data.get("timeframe", "H1")

        # 1. Cancel previous signal for same pair
        self._cancel_pair(pair)

        # 2. Pre-signal gate
        gate = self._pre_signal_gate(signal_data)
        if not gate["pass"]:
            return None

        # 3. Correlation guard
        if self._correlation_conflict(pair):
            return None

        # 4. Build signal
        expiry_min = self.expiry_map.get(timeframe, 60)
        signal_id = str(uuid.uuid4())[:8]
        now = datetime.now(timezone.utc)

        signal = {
            "signal_id": signal_id,
            "stream": "FOREX",
            "pair": pair,
            "direction": signal_data.get("direction", "LONG").upper(),
            "timeframe": timeframe,
            "entry": signal_data["entry"],
            "sl": signal_data.get("sl", 0.0),
            "tp": signal_data.get("tp", 0.0),
            "rr": signal_data.get("rr", 1.5),
            "lot_size": signal_data.get("lot_size", 0.01),
            "risk_pct": signal_data.get("risk_pct", 0.02),
            "confidence": signal_data.get("confidence", 0.0),
            "win_rate": signal_data.get("wr", 0.0),
            "total_trades": signal_data.get("total_trades", 0),
            "strategy_id": signal_data.get("strategy_id", "unknown"),
            "created_at": now.isoformat(),
            "expires_at": (now + timedelta(minutes=expiry_min)).isoformat(),
            "status": "ACTIVE",
        }

        # 5. Register
        self.active_signals[signal_id] = signal
        self.active_pairs.add(pair)

        # 6. Update pocket manager (trade opened)
        pocket_manager.update_trade_opened("FOREX", signal["risk_pct"])

        logger.info(f"Signal fired: {pair} {signal['direction']} [{timeframe}] "
                    f"entry={signal['entry']} id={signal_id}")
        return signal

    # ── CANCEL ──────────────────────────────────────────
    def _cancel_pair(self, pair: str):
        """Remove any active signal for this pair."""
        to_remove = []
        for sig_id, sig in self.active_signals.items():
            if sig["pair"] == pair:
                to_remove.append(sig_id)

        for sig_id in to_remove:
            old = self.active_signals.pop(sig_id, None)
            if old:
                logger.info(f"Cancelled previous signal: {pair} id={sig_id}")
                # Release heat from pocket manager
                pocket_manager.update_trade_closed(
                    "FOREX", pnl=0.0, risk_pct=old["risk_pct"]
                )

        if pair in self.active_pairs:
            self.active_pairs.discard(pair)

    # ── CLOSE SIGNAL ────────────────────────────────────
    def close_signal(self, signal_id: str, outcome: str, pnl: float = 0.0):
        """
        Called when operator taps WIN/LOSS/BE/SKIP.
        outcome: 'WIN', 'LOSS', 'BE', 'SKIP'
        """
        sig = self.active_signals.pop(signal_id, None)
        if not sig:
            logger.warning(f"close_signal: unknown id {signal_id}")
            return None

        sig["status"] = outcome
        sig["closed_at"] = datetime.now(timezone.utc).isoformat()
        sig["pnl"] = pnl

        # Update pocket manager
        pocket_manager.update_trade_closed(sig["stream"], pnl, sig["risk_pct"])
        self.active_pairs.discard(sig["pair"])

        logger.info(f"Signal closed: {sig['pair']} {outcome} pnl={pnl} id={signal_id}")
        return sig

    # ── GET ACTIVE ──────────────────────────────────────
    def get_active_signals(self) -> list[dict]:
        """Return all active signals for dashboard display."""
        return list(self.active_signals.values())

    # ── CLEANUP EXPIRED ─────────────────────────────────
    def cleanup_expired(self):
        """Remove signals past expiry. Call every 60s."""
        now = datetime.now(timezone.utc)
        expired = []
        for sig_id, sig in self.active_signals.items():
            expires = datetime.fromisoformat(sig["expires_at"])
            if now > expires:
                expired.append(sig_id)

        for sig_id in expired:
            sig = self.active_signals.pop(sig_id)
            sig["status"] = "EXPIRED"
            self.active_pairs.discard(sig["pair"])
            logger.debug(f"Signal expired: {sig['pair']} id={sig_id}")

        if expired:
            logger.info(f"Cleaned up {len(expired)} expired signals")


forex_signal_engine = ForexSignalEngine()
