import asyncio
import os
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple


@dataclass
class PendingAutoJoin:
    chat_id: int
    target_pos: int
    message_thread_id: Optional[int]
    created_at: datetime
    done: bool = False


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


AUTO_JOIN_ENABLED = _env_bool("AUTO_JOIN_ENABLED", False)
AUTO_JOIN_CHAT_ID = int(os.getenv("AUTO_JOIN_CHAT_ID", "0") or "0")
AUTO_JOIN_USER_ID = int(os.getenv("AUTO_JOIN_USER_ID", "0") or "0")
AUTO_JOIN_USER_FIRST_NAME = os.getenv("AUTO_JOIN_USER_FIRST_NAME", "").strip()
AUTO_JOIN_USER_USERNAME = os.getenv("AUTO_JOIN_USER_USERNAME", "").strip()
AUTO_JOIN_MIN_POS = int(os.getenv("AUTO_JOIN_MIN_POS", "2") or "2")
AUTO_JOIN_MAX_POS = int(os.getenv("AUTO_JOIN_MAX_POS", "4") or "4")
AUTO_JOIN_TTL_HOURS = int(os.getenv("AUTO_JOIN_TTL_HOURS", "24") or "24")

if AUTO_JOIN_MIN_POS > AUTO_JOIN_MAX_POS:
    AUTO_JOIN_MIN_POS, AUTO_JOIN_MAX_POS = AUTO_JOIN_MAX_POS, AUTO_JOIN_MIN_POS

_message_locks: Dict[Tuple[int, int], asyncio.Lock] = {}
_pending_rules: Dict[Tuple[int, int], PendingAutoJoin] = {}


def cleanup_expired_rules() -> None:
    now = datetime.utcnow()
    ttl_delta = timedelta(hours=AUTO_JOIN_TTL_HOURS)
    expired_ids = [
        key
        for key, rule in _pending_rules.items()
        if now - rule.created_at >= ttl_delta
    ]
    for key in expired_ids:
        _pending_rules.pop(key, None)

    for key, lock in list(_message_locks.items()):
        if key not in _pending_rules and not lock.locked():
            _message_locks.pop(key, None)


def _make_key(chat_id: int, message_id: int) -> Tuple[int, int]:
    return chat_id, message_id


def get_lock(chat_id: int, message_id: int) -> asyncio.Lock:
    cleanup_expired_rules()
    key = _make_key(chat_id, message_id)
    lock = _message_locks.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _message_locks[key] = lock
    return lock


def register_pending_rule(chat_id: int, message_id: int, message_thread_id: Optional[int]) -> None:
    cleanup_expired_rules()
    if not AUTO_JOIN_ENABLED:
        return
    if chat_id != AUTO_JOIN_CHAT_ID:
        return
    if not AUTO_JOIN_USER_FIRST_NAME or not AUTO_JOIN_USER_USERNAME:
        return
    target_pos = random.randint(AUTO_JOIN_MIN_POS, AUTO_JOIN_MAX_POS)
    _pending_rules[_make_key(chat_id, message_id)] = PendingAutoJoin(
        chat_id=chat_id,
        target_pos=target_pos,
        message_thread_id=message_thread_id,
        created_at=datetime.utcnow(),
        done=False
    )


def get_pending_rule(chat_id: int, message_id: int) -> Optional[PendingAutoJoin]:
    cleanup_expired_rules()
    return _pending_rules.get(_make_key(chat_id, message_id))


def complete_or_cancel_rule(chat_id: int, message_id: int) -> None:
    _pending_rules.pop(_make_key(chat_id, message_id), None)
