"""
Razorpay adapter boundary -- Execution layer.

CRITICAL SEMANTICS: Razorpay's test-mode API does not "retry a failed
payment_id." When test_mode_payment_link execution is eventually enabled,
retry_now/retry_after_6h/retry_after_24h create a NEW Payment Link for a
new payment attempt -- the failed payment_id is never resurrected.

This module defines the adapter interface and a safe-by-default client.
No real network calls are made anywhere in this file at import time or
during tests -- a live call requires explicit config AND explicit mode
selection by the caller (the executor), never triggered by import alone.
"""

from dataclasses import dataclass

from app.config import settings


@dataclass
class PaymentLinkResult:
    """What a real Razorpay Payment Link creation would return.
    Field names intentionally mirror Razorpay's actual Payment Link
    concept, not a generic 'retry' concept."""
    payment_link_id: str
    payment_link_url: str
    status: str


class RazorpayNotConfiguredError(Exception):
    """Raised when test_mode_payment_link execution is requested but
    no Razorpay credentials are configured. Never silently falls back
    to stub -- that would hide a real configuration problem."""
    pass


class RazorpayAdapter:
    """
    Adapter boundary for the future real Razorpay test-mode client.

    is_configured() must be checked by callers before attempting any
    real call. This class makes NO network calls in Phase 10 -- the
    actual HTTP integration is deliberately deferred until real
    credentials exist; create_payment_link() raises NotImplementedError
    for now rather than pretending to call an API that isn't wired up.
    """

    def __init__(self):
        self._key_id = settings.razorpay_key_id
        self._key_secret = settings.razorpay_key_secret

    def is_configured(self) -> bool:
        return bool(self._key_id) and bool(self._key_secret)

    def create_payment_link(self, *, amount_inr: float, payment_id: str, description: str) -> PaymentLinkResult:
        """
        Would create a NEW Razorpay test-mode Payment Link representing
        a new payment attempt -- never a 'retry' of payment_id.

        Not implemented in Phase 10: no real Razorpay SDK/HTTP call exists
        yet. Raises RazorpayNotConfiguredError if credentials are missing
        (the expected case right now), or NotImplementedError if credentials
        ARE present but the real call hasn't been built yet -- this makes
        the "not yet built" state distinguishable from "not yet configured."
        """
        if not self.is_configured():
            raise RazorpayNotConfiguredError(
                "Razorpay test-mode credentials are not configured. "
                "Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET to enable "
                "test_mode_payment_link execution."
            )
        raise NotImplementedError(
            "Real Razorpay Payment Link creation is not yet implemented. "
            "Credentials are present, but the HTTP integration itself is "
            "deferred to a later phase."
        )