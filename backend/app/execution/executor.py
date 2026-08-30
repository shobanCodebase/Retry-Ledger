"""
Execution layer -- Phase 10.

BOUNDARY (non-negotiable):
This module receives an ALREADY-AUTHORIZED final_action from the
orchestrator/policy layer. It never chooses an action, never computes
EV, never overrides policy, never calls the LLM, never touches
simulator internals. Its only job is to execute (or stub-execute) a
decision that has already been made, idempotently, with a structured
result.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime, UTC
from enum import Enum


class ExecutionMode(str, Enum):
    STUB = "stub"
    TEST_MODE_PAYMENT_LINK = "test_mode_payment_link"


class ExecutionStatus(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    ESCALATED = "escalated"  # distinct from success/failure -- human handoff, not a payment outcome


SUPPORTED_ACTIONS = {
    "retry_now",
    "retry_after_6h",
    "retry_after_24h",
    "notify_customer",
    "escalate_human",
}


@dataclass
class ExecutionResult:
    execution_id: str
    action: str
    execution_mode: ExecutionMode
    status: ExecutionStatus
    idempotency_key: str
    message: str
    timestamp: datetime
    external_api_called: bool
    no_real_payment_processed: bool = True  # stub mode always True; real mode would set this per-call


def build_idempotency_key(payment_id: str, attempt_number: int, action: str) -> str:
    """payment_id + attempt_number + action, matching the DB-level
    idempotency story from Phase 2's unique payment_id constraint and
    Phase 8's rule_idempotency check -- same conceptual key, now made
    concrete for execution."""
    return f"{payment_id}:{attempt_number}:{action}"


class Executor:
    """
    Executes an already-authorized final_action.

    Idempotency store is in-memory for Phase 10 (a dict keyed by
    idempotency_key) -- this is sufficient for the executor's own
    contract ("don't double-execute within this process") and is
    explicitly NOT the durable audit record; Phase 11's audit ledger
    is the durable, cross-process source of truth. Documented here so
    it's not mistaken for a persistence layer.
    """

    def __init__(self, mode: ExecutionMode = ExecutionMode.STUB):
        self.mode = mode
        self._executed: dict[str, ExecutionResult] = {}

    def execute(self, *, payment_id: str, attempt_number: int, action: str, amount_inr: float) -> ExecutionResult:
        if action not in SUPPORTED_ACTIONS:
            raise ValueError(f"Unsupported action: {action!r}. Must be one of {SUPPORTED_ACTIONS}")

        idempotency_key = build_idempotency_key(payment_id, attempt_number, action)

        if idempotency_key in self._executed:
            # return the SAME prior result -- no new execution, no new
            # external call, no new execution_id
            return self._executed[idempotency_key]

        if self.mode == ExecutionMode.STUB:
            result = self._execute_stub(action, idempotency_key, amount_inr)
        elif self.mode == ExecutionMode.TEST_MODE_PAYMENT_LINK:
            result = self._execute_test_mode(action, idempotency_key, payment_id, amount_inr)
        else:
            raise ValueError(f"Unknown execution mode: {self.mode!r}")

        self._executed[idempotency_key] = result
        return result

    def _execute_stub(self, action: str, idempotency_key: str, amount_inr: float) -> ExecutionResult:
        """Deterministic stub behavior -- no external API call, ever.
        Every action produces a structured, clearly-labeled result."""
        execution_id = f"stub_{uuid.uuid4().hex[:12]}"
        timestamp = datetime.now(UTC)

        if action in ("retry_now", "retry_after_6h", "retry_after_24h"):
            message = (
                f"[STUB] Would create a new Razorpay test-mode Payment Link "
                f"for a NEW payment attempt (amount=₹{amount_inr}). "
                f"No real payment was processed. This does not retry the "
                f"original failed payment_id."
            )
        elif action == "notify_customer":
            message = "[STUB] Would send a customer notification. No real notification was sent."
        elif action == "escalate_human":
            message = "[STUB] Escalated to human review queue. No payment action taken."
        else:
            # unreachable given the SUPPORTED_ACTIONS guard in execute(),
            # but kept explicit rather than assuming
            raise ValueError(f"No stub behavior defined for action: {action!r}")

        status = ExecutionStatus.ESCALATED if action == "escalate_human" else ExecutionStatus.SUCCESS

        return ExecutionResult(
            execution_id=execution_id,
            action=action,
            execution_mode=ExecutionMode.STUB,
            status=status,
            idempotency_key=idempotency_key,
            message=message,
            timestamp=timestamp,
            external_api_called=False,
            no_real_payment_processed=True,
        )

    def _execute_test_mode(self, action: str, idempotency_key: str, payment_id: str, amount_inr: float) -> ExecutionResult:
        """Real Razorpay test-mode execution path. Not exercised by Phase
        10's stub-only requirement, but the interface exists now so
        switching modes later requires no changes to the orchestration,
        policy, or decision layers -- only this method needs real
        implementation once credentials + the adapter's HTTP call exist."""
        from app.execution.razorpay_adapter import RazorpayAdapter, RazorpayNotConfiguredError

        adapter = RazorpayAdapter()
        execution_id = f"live_{uuid.uuid4().hex[:12]}"
        timestamp = datetime.now(UTC)

        if action in ("retry_now", "retry_after_6h", "retry_after_24h"):
            try:
                link = adapter.create_payment_link(
                    amount_inr=amount_inr, payment_id=payment_id,
                    description=f"New payment attempt (not a retry of {payment_id})",
                )
                return ExecutionResult(
                    execution_id=execution_id, action=action,
                    execution_mode=ExecutionMode.TEST_MODE_PAYMENT_LINK,
                    status=ExecutionStatus.SUCCESS, idempotency_key=idempotency_key,
                    message=f"Payment Link created: {link.payment_link_url}",
                    timestamp=timestamp, external_api_called=True,
                    no_real_payment_processed=False,
                )
            except RazorpayNotConfiguredError as e:
                return ExecutionResult(
                    execution_id=execution_id, action=action,
                    execution_mode=ExecutionMode.TEST_MODE_PAYMENT_LINK,
                    status=ExecutionStatus.FAILURE, idempotency_key=idempotency_key,
                    message=str(e), timestamp=timestamp,
                    external_api_called=False, no_real_payment_processed=True,
                )
        elif action == "notify_customer":
            return ExecutionResult(
                execution_id=execution_id, action=action,
                execution_mode=ExecutionMode.TEST_MODE_PAYMENT_LINK,
                status=ExecutionStatus.SUCCESS, idempotency_key=idempotency_key,
                message="Customer notification dispatched (test mode).",
                timestamp=timestamp, external_api_called=False,
                no_real_payment_processed=True,
            )
        else:  # escalate_human
            return ExecutionResult(
                execution_id=execution_id, action=action,
                execution_mode=ExecutionMode.TEST_MODE_PAYMENT_LINK,
                status=ExecutionStatus.ESCALATED, idempotency_key=idempotency_key,
                message="Escalated to human review queue.",
                timestamp=timestamp, external_api_called=False,
                no_real_payment_processed=True,
            )