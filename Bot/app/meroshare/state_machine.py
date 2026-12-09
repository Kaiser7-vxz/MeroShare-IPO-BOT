import logging
from typing import List, Optional
from Bot.app.models import ExecutionState, Account

logger = logging.getLogger("meroshare_bot")


class StateTracker:
    """Tracks state transitions for an account application run."""

    def __init__(self, account: Account):
        self.account = account
        self.current_state = ExecutionState.LOGIN_STARTED
        self.history: List[ExecutionState] = []
        self.selected_ipo_name: Optional[str] = None
        self.transition_to(ExecutionState.LOGIN_STARTED)

    def transition_to(self, state: ExecutionState, details: str = "") -> None:
        self.current_state = state
        self.history.append(state)
        detail_msg = f" | {details}" if details else ""
        logger.info("[%s] State: %s%s", self.account.name, state.value, detail_msg)

    def is_failed(self) -> bool:
        return "FAIL" in self.current_state.value or "ERROR" in self.current_state.value or "INVALID" in self.current_state.value or "UNEXPECTED" in self.current_state.value

    def is_completed(self) -> bool:
        return self.current_state == ExecutionState.APPLICATION_SUCCESS
