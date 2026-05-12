"""
QES Binary Signal Engine — Production (Plumbing Only)
Rapid-fire, EV-gated, conflict resolver, pre-signal warner.
No LLM logic.
"""
import uuid
from datetime import datetime, timezone, timedelta
from loguru import logger
from configs.settings import settings
from core.pocket_manager import pocket_manager
from core.risk_engine import risk_engine
from core.stream_controller import stream_controller


class BinarySignalEngine:
    """Binary rapid-fire signal engine."""

    def __init__(self):
        self.active_signals: dict[str, dict] = {}  # {signal_id: signal}
        self.expiry_min_map = {
            "5M": 5,
            "10M": 10,
            "15M": 15,
            "30M": 30,
        }
        self.payout = settings.BINARY_PAYOUT
        logger.info(f"BinarySignalEngine init | payout={self.payout}")

    # ── PRE‑SIGNAL GATE ─────────────────────────────────
    def _pre_signal_gate(self, signal: dict) -> dict:
        """
        Pocket manager + risk engine gate.
        Binary-specific: rapid-fire allowed, but heat limits apply.
        """
        stream_state = pocket_manager.get_state("BINARY")
        current_time = datetime.now(timezone.utc)

        gate = risk_engine.pre_signal_check(stream_state, "BINARY", current_time)
        if not gate["pass"]:
            logger.warning(f"Binary gate blocked: {gate['reason']}")
            return gate

        # EV check
        wr = signal.get("win_rate", 0.0)
        ev = (wr * self.payout) - ((1 - wr) * 1.0)
        min_ev = settings.BINARY_MIN_EV
        if ev < min_ev:
            return {"pass": False, "reason": "ev_under_threshold", "ev": ev}

        # WR floor
        expiry = signal.get("expiry_min", 5)
        min_wr = settings.BINARY_5M_MIN_WIN_RATE if expiry <= 5 else settings.BINARY_10M_MIN_WIN_RATE
        if wr < min_wr:
            return {"pass": False, "reason": "wr_under_threshold", "wr": wr}

        return {"pass": True, "reason": "ok", "ev": ev}

    # ── CONFLICT RESOLVER ───────────────────────────────
    def _resolve_conflicts(self, candidate_signals: list[dict]) -> list[dict]:
        """
        For rapid-fire, multiple strategies may fire for same pair+expiry.
        Conflict resolution: highest confidence wins.
        """
        conflicts = {}
        for sig in candidate_signals:
            key = f"{sig['pair']}_{sig['expiry_min']}"
            if key not in conflicts:
                conflicts[key] = []
            conflicts[key].append(sig)

        resolved = []
        for key, sigs in conflicts.items():
            best = max(sigs, key=lambda x: x.get("confidence", 0))
            resolved.append(best)

        return resolved

    # ── PROCESS TICK ────────────────────────────────────
    def process_tick(self, price_data: dict, strategies: list[dict]) -> list[dict]:
        """
        Receives price dict {pair: bid, ask} and candidate strategies from vault.
        Returns list of signals ready to fire.
        """
        # Stream gate
        if not stream_controller.binary_enabled:
            return []

        candidate_signals = []

        for strat in strategies:
            pair = strat["pair"]
            price = price_data.get(pair, {}).get("bid", 0.0)
            if price <= 0:
                continue

            # Strategy trigger logic (plumbing placeholder)
            triggered = True  # Replace with actual logic later
            if not triggered:
                continue

            expiry_min = strat.get("expiry_min", 5)
            wr = strat.get("win_rate", 0.62)
            confidence = strat.get("confidence", 0.0)
            direction = strat.get("direction", "CALL")

            candidate = {
                "pair": pair,
                "direction": direction,
                "expiry_min": expiry_min,
                "entry": price,
                "win_rate": wr,
                "confidence": confidence,
                "strategy_id": strat.get("id", "unknown"),
                "risk_pct": strat.get("risk_pct", 0.02),
                "stake": 0.0,  # Will be calculated
            }

            gate = self._pre_signal_gate(candidate)
            if not gate["pass"]:
                continue

            candidate["ev"] = gate.get("ev", 0.0)
            candidate["gate_pass"] = True
            candidate_signals.append(candidate)

        # Conflict resolution
        resolved = self._resolve_conflicts(candidate_signals)

        # Finalize signals
        for sig in resolved:
            sig["signal_id"] = str(uuid.uuid4())[:8]
            sig["created_at"] = datetime.now(timezone.utc).isoformat()
            sig["expires_at"] = (
                datetime.now(timezone.utc) + timedelta(minutes=sig["expiry_min"])
            ).isoformat()
            sig["status"] = "ACTIVE"

            # Stake calculation
            stake = risk_engine.calculate_binary_stake(
                pocket_manager.get_state("BINARY")["balance"],
                wr=sig["win_rate"],
            )
            sig["stake"] = stake

            # Register
            self.active_signals[sig["signal_id"]] = sig
            pocket_manager.update_trade_opened("BINARY", sig["risk_pct"])

            logger.info(
                f"Binary signal fired: {sig['pair']} {sig['direction']} "
                f"[{sig['expiry_min']}M] stake={stake} ev={sig.get('ev', 0)}"
            )

        return resolved

    # ── CLOSE SIGNAL ────────────────────────────────────
    def close_signal(self, signal_id: str, outcome: str, profit: float = 0.0):
        """
        outcome: 'WIN', 'LOSS', 'BE'
        Binary WIN profit = stake × payout, LOSS = -stake.
        """
        sig = self.active_signals.pop(signal_id, None)
        if not sig:
            logger.warning(f"Binary close_signal: unknown id {signal_id}")
            return None

        sig["status"] = outcome
        sig["closed_at"] = datetime.now(timezone.utc).isoformat()
        sig["profit"] = profit

        pocket_manager.update_trade_closed("BINARY", profit, sig["risk_pct"])
        logger.info(f"Binary closed: {sig['pair']} {outcome} profit={profit}")
        return sig

    # ── GET ACTIVE ──────────────────────────────────────
    def get_active_signals(self) -> list[dict]:
        return list(self.active_signals.values())

    # ── CLEANUP ─────────────────────────────────────────
    def cleanup_expired(self):
        """Remove expired binary signals."""
        now = datetime.now(timezone.utc)
        expired = []
        for sig_id, sig in self.active_signals.items():
            expires = datetime.fromisoformat(sig["expires_at"])
            if now > expires:
                expired.append(sig_id)

        for sig_id in expired:
            sig = self.active_signals.pop(sig_id)
            sig["status"] = "EXPIRED"
            logger.debug(f"Binary expired: {sig['pair']}")
            pocket_manager.update_trade_closed("BINARY", 0.0, sig["risk_pct"])

        if expired:
            logger.info(f"Cleaned up {len(expired)} expired binary signals")


binary_signal_engine = BinarySignalEngine()
