from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional


class DoorState(Enum):
    DISARMED = auto()
    ARMED = auto()
    PENDING_VERIFICATION = auto()


@dataclass
class SessionState:
    door_state: DoorState = DoorState.DISARMED
    pending_item_code: Optional[str] = None
    pending_actor_user_id: Optional[str] = None
    pending_reason: Optional[str] = None  # e.g. "unverified_removal"


def on_door_open(state: SessionState) -> None:
    state.door_state = DoorState.ARMED
    state.pending_item_code = None
    state.pending_actor_user_id = None
    state.pending_reason = None


def on_removal_detected(state: SessionState) -> None:
    if state.door_state == DoorState.ARMED:
        state.door_state = DoorState.PENDING_VERIFICATION


def on_verification_success(state: SessionState) -> None:
    state.door_state = DoorState.ARMED
    state.pending_item_code = None
    state.pending_actor_user_id = None
    state.pending_reason = None


def on_verification_failed(state: SessionState, item_code: str | None, actor_user_id: str | None) -> None:
    state.door_state = DoorState.PENDING_VERIFICATION
    state.pending_item_code = item_code
    state.pending_actor_user_id = actor_user_id
    state.pending_reason = "unverified_removal"


def on_door_close(state: SessionState) -> bool:
    """
    Returns: should_alert
    """
    should_alert = (
        state.door_state == DoorState.PENDING_VERIFICATION
        and state.pending_reason == "unverified_removal"
    )
    state.door_state = DoorState.DISARMED
    # Clear pending after close
    state.pending_item_code = None
    state.pending_actor_user_id = None
    state.pending_reason = None
    return should_alert
