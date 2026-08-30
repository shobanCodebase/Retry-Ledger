import pytest

from app.execution.executor import (
    Executor, ExecutionMode, ExecutionStatus, SUPPORTED_ACTIONS, build_idempotency_key,
)
from app.execution.razorpay_adapter import RazorpayAdapter, RazorpayNotConfiguredError


@pytest.fixture
def stub_executor():
    return Executor(mode=ExecutionMode.STUB)


@pytest.mark.parametrize("action", sorted(SUPPORTED_ACTIONS))
def test_every_action_executes_in_stub_mode(stub_executor, action):
    result = stub_executor.execute(payment_id="p1", attempt_number=1, action=action, amount_inr=1000.0)
    assert result.action == action
    assert result.execution_mode == ExecutionMode.STUB
    assert result.no_real_payment_processed is True


def test_stub_mode_never_calls_external_api(stub_executor):
    for action in SUPPORTED_ACTIONS:
        result = stub_executor.execute(payment_id="p2", attempt_number=1, action=action, amount_inr=1000.0)
        assert result.external_api_called is False


def test_idempotent_repeated_execution_returns_same_result(stub_executor):
    r1 = stub_executor.execute(payment_id="p3", attempt_number=1, action="retry_now", amount_inr=5000.0)
    r2 = stub_executor.execute(payment_id="p3", attempt_number=1, action="retry_now", amount_inr=5000.0)
    assert r1.execution_id == r2.execution_id
    assert r1 == r2


def test_different_idempotency_keys_produce_independent_executions(stub_executor):
    r1 = stub_executor.execute(payment_id="p4", attempt_number=1, action="retry_now", amount_inr=1000.0)
    r2 = stub_executor.execute(payment_id="p4", attempt_number=2, action="retry_now", amount_inr=1000.0)
    r3 = stub_executor.execute(payment_id="p4", attempt_number=1, action="retry_after_6h", amount_inr=1000.0)
    assert r1.execution_id != r2.execution_id != r3.execution_id
    assert len({r1.execution_id, r2.execution_id, r3.execution_id}) == 3


def test_build_idempotency_key_format():
    key = build_idempotency_key("pay_abc", 2, "retry_now")
    assert key == "pay_abc:2:retry_now"


def test_structured_success_result_shape(stub_executor):
    result = stub_executor.execute(payment_id="p5", attempt_number=1, action="notify_customer", amount_inr=1000.0)
    assert result.status == ExecutionStatus.SUCCESS
    assert result.execution_id
    assert result.idempotency_key
    assert result.message
    assert result.timestamp is not None


def test_escalate_human_is_escalated_status_not_success(stub_executor):
    """Directly proves requirement #8: escalate_human must be
    distinguishable from a successful payment execution."""
    result = stub_executor.execute(payment_id="p6", attempt_number=1, action="escalate_human", amount_inr=1000.0)
    assert result.status == ExecutionStatus.ESCALATED
    assert result.status != ExecutionStatus.SUCCESS
    assert result.external_api_called is False


def test_unsupported_action_raises_value_error(stub_executor):
    with pytest.raises(ValueError):
        stub_executor.execute(payment_id="p7", attempt_number=1, action="not_a_real_action", amount_inr=1000.0)


def test_no_real_razorpay_credentials_means_adapter_not_configured():
    """Confirms missing credentials cannot accidentally trigger a live
    call -- is_configured() is the explicit gate the adapter checks."""
    adapter = RazorpayAdapter()
    assert adapter.is_configured() is False


def test_adapter_raises_not_configured_without_credentials():
    adapter = RazorpayAdapter()
    with pytest.raises(RazorpayNotConfiguredError):
        adapter.create_payment_link(amount_inr=1000.0, payment_id="p8", description="test")


def test_stub_message_never_claims_retry_of_failed_payment(stub_executor):
    """Guards the accurate-semantics requirement directly: stub messages
    for retry actions must describe a NEW payment attempt, never claim
    the failed payment_id was retried/resurrected."""
    for action in ("retry_now", "retry_after_6h", "retry_after_24h"):
        result = stub_executor.execute(payment_id="p9", attempt_number=1, action=action, amount_inr=1000.0)
        assert "new payment attempt" in result.message.lower()
        assert "does not retry" in result.message.lower()