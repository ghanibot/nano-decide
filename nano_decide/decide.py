"""DecisionQueue — human-in-the-loop approval for agent decisions."""
from __future__ import annotations
import hashlib, os, threading, time
from datetime import datetime
from typing import List, Optional

from nano_decide.store import DecisionStore


def _default_path() -> str:
    custom = os.environ.get("NANO_DECIDE_PATH")
    if custom:
        return custom
    return os.path.join(os.path.expanduser("~"), ".nano-decide", "decisions.db")


def _make_id(agent_id: str, question: str) -> str:
    h = hashlib.sha256(f"{agent_id}:{question}:{datetime.now().isoformat()}".encode()).hexdigest()[:10]
    return f"dec_{h}"


class DecisionQueue:
    """
    Human-in-the-loop decision queue.
    Agents flag decisions that need human approval before proceeding.

    Door 1 — blocking (agent waits for human):
        q = DecisionQueue()
        choice = q.ask(
            agent_id="finance",
            question="Approve $50,000 Q3 marketing budget?",
            options=["approve", "reject", "reduce_to_25k"],
            default_choice="reject",  # fallback if human doesn't respond
            timeout_secs=3600,        # 1 hour timeout
        )
        if choice == "approve":
            proceed_with_budget()

    Door 2 — non-blocking (agent fires and forgets, picks up result later):
        decision_id = q.flag(agent_id="ceo", question="...")
        # later...
        result = q.get_result(decision_id)
    """

    def __init__(self, path: str = "") -> None:
        self._store = DecisionStore(path or _default_path())

    # ── Agent API ──────────────────────────────────────────────────────────────

    def ask(
        self,
        agent_id: str,
        question: str,
        options: List[str] = None,
        default_choice: str = "no",
        context: dict = None,
        timeout_secs: int = 3600,
        poll_interval: float = 2.0,
    ) -> str:
        """
        Block until human decides (or timeout → default_choice).
        Returns the chosen option string.
        """
        decision_id = self.flag(
            agent_id=agent_id,
            question=question,
            options=options,
            default_choice=default_choice,
            context=context,
            timeout_secs=timeout_secs,
        )
        return self._wait(decision_id, timeout_secs, poll_interval, default_choice)

    def flag(
        self,
        agent_id: str,
        question: str,
        options: List[str] = None,
        default_choice: str = "no",
        context: dict = None,
        timeout_secs: int = 3600,
    ) -> str:
        """
        Non-blocking. Queue a decision, return decision_id.
        Agent can check result later with get_result(decision_id).
        """
        decision_id = _make_id(agent_id, question)
        self._store.add(
            id=decision_id,
            agent_id=agent_id,
            question=question,
            context=context or {},
            options=options or ["yes", "no"],
            default_choice=default_choice,
            timeout_secs=timeout_secs,
        )
        return decision_id

    def get_result(self, decision_id: str) -> Optional[str]:
        """
        Get result of a previously flagged decision.
        Returns choice string, or None if still pending.
        """
        self._store.expire_timeouts()
        record = self._store.get(decision_id)
        if not record:
            return None
        if record["status"] == "pending":
            return None
        return record["choice"]

    # ── Human API ──────────────────────────────────────────────────────────────

    def approve(self, decision_id: str, choice: str = "yes", reason: str = "") -> None:
        """Human approves a decision with a specific choice."""
        self._store.decide(decision_id, choice, reason)

    def reject(self, decision_id: str, reason: str = "") -> None:
        """Human explicitly rejects a decision."""
        self._store.reject(decision_id, reason)

    def pending(self) -> List[dict]:
        """List all decisions waiting for human response."""
        self._store.expire_timeouts()
        return self._store.list_pending()

    def history(self, limit: int = 50) -> List[dict]:
        """Full decision history."""
        return self._store.list_all(limit)

    def stats(self) -> dict:
        all_d = self._store.list_all(limit=10000)
        return {
            "total": len(all_d),
            "pending": sum(1 for d in all_d if d["status"] == "pending"),
            "decided": sum(1 for d in all_d if d["status"] == "decided"),
            "rejected": sum(1 for d in all_d if d["status"] == "rejected"),
            "timeout": sum(1 for d in all_d if d["status"] == "timeout"),
        }

    # ── Internal ───────────────────────────────────────────────────────────────

    def _wait(self, decision_id: str, timeout: float, interval: float, default: str) -> str:
        deadline = time.time() + timeout
        while time.time() < deadline:
            result = self.get_result(decision_id)
            if result is not None:
                return result
            time.sleep(interval)
        return default
