import asyncio
import logging
from typing import Optional, Callable
from stealthops.policy.approval import (
    ApprovalProvider,
    ApprovalRequest,
    ApprovalDecision,
)

logger = logging.getLogger("stealthops.ui.approval")


class TUIApprovalProvider(ApprovalProvider):
    """Textual TUI approval provider. Bridges AgentLoop requests to the TUI ApprovalModal."""

    def __init__(self, request_handler: Optional[Callable[[ApprovalRequest, asyncio.Future], None]] = None):
        self._request_handler = request_handler
        self._pending_future: Optional[asyncio.Future[ApprovalDecision]] = None

    def set_handler(self, handler: Callable[[ApprovalRequest, asyncio.Future], None]) -> None:
        self._request_handler = handler

    def cancel_pending(self) -> None:
        """Safely resolve any pending approval request with CANCEL."""
        if self._pending_future and not self._pending_future.done():
            self._pending_future.set_result(ApprovalDecision.CANCEL)

    async def request_approval(
        self, request: ApprovalRequest, timeout_s: float = 30.0
    ) -> ApprovalDecision:
        if not self._request_handler:
            logger.warning("No TUI approval request handler registered. Falling back to DENY.")
            return ApprovalDecision.DENY

        loop = asyncio.get_running_loop()
        future: asyncio.Future[ApprovalDecision] = loop.create_future()
        self._pending_future = future

        # Trigger TUI modal display via registered handler
        self._request_handler(request, future)

        try:
            decision = await asyncio.wait_for(future, timeout=timeout_s)
            logger.info(f"[{request.command_id}] TUI Approval Decision: {decision}")
            return decision
        except asyncio.TimeoutError:
            logger.warning(f"[{request.command_id}] TUI Approval TIMEOUT after {timeout_s}s")
            return ApprovalDecision.TIMEOUT
        except asyncio.CancelledError:
            logger.warning(f"[{request.command_id}] TUI Approval CANCELLED")
            return ApprovalDecision.CANCEL
        finally:
            self._pending_future = None
