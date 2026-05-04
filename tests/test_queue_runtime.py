import asyncio
from datetime import datetime, timedelta

from src.services import queue_runtime


def _reset_runtime_state():
    queue_runtime._pending_rules.clear()
    queue_runtime._message_locks.clear()


def test_rules_are_isolated_for_same_message_id_across_chats():
    _reset_runtime_state()
    old_enabled = queue_runtime.AUTO_JOIN_ENABLED
    old_chat_id = queue_runtime.AUTO_JOIN_CHAT_ID
    old_first = queue_runtime.AUTO_JOIN_USER_FIRST_NAME
    old_username = queue_runtime.AUTO_JOIN_USER_USERNAME
    try:
        queue_runtime.AUTO_JOIN_ENABLED = True
        queue_runtime.AUTO_JOIN_CHAT_ID = 100
        queue_runtime.AUTO_JOIN_USER_FIRST_NAME = "Sergey"
        queue_runtime.AUTO_JOIN_USER_USERNAME = "shorinss"

        queue_runtime.register_pending_rule(100, 42, None)
        queue_runtime.register_pending_rule(200, 42, None)

        assert queue_runtime.get_pending_rule(100, 42) is not None
        assert queue_runtime.get_pending_rule(200, 42) is None
    finally:
        queue_runtime.AUTO_JOIN_ENABLED = old_enabled
        queue_runtime.AUTO_JOIN_CHAT_ID = old_chat_id
        queue_runtime.AUTO_JOIN_USER_FIRST_NAME = old_first
        queue_runtime.AUTO_JOIN_USER_USERNAME = old_username
        _reset_runtime_state()


def test_complete_does_not_remove_lock():
    _reset_runtime_state()
    lock = queue_runtime.get_lock(1, 1)
    queue_runtime.complete_or_cancel_rule(1, 1)
    same_lock = queue_runtime.get_lock(1, 1)
    assert lock is same_lock


def test_cleanup_does_not_remove_locked_lock():
    _reset_runtime_state()
    lock = queue_runtime.get_lock(10, 10)

    async def _hold_lock():
        async with lock:
            queue_runtime.cleanup_expired_rules()
            assert queue_runtime.get_lock(10, 10) is lock

    asyncio.run(_hold_lock())


def test_cleanup_removes_unlocked_orphan_lock():
    _reset_runtime_state()
    lock = queue_runtime.get_lock(20, 20)
    assert lock is not None
    queue_runtime.cleanup_expired_rules()
    recreated = queue_runtime.get_lock(20, 20)
    assert recreated is not lock


def test_cleanup_removes_expired_rule():
    _reset_runtime_state()
    old_enabled = queue_runtime.AUTO_JOIN_ENABLED
    old_chat_id = queue_runtime.AUTO_JOIN_CHAT_ID
    old_first = queue_runtime.AUTO_JOIN_USER_FIRST_NAME
    old_username = queue_runtime.AUTO_JOIN_USER_USERNAME
    old_ttl = queue_runtime.AUTO_JOIN_TTL_HOURS
    try:
        queue_runtime.AUTO_JOIN_ENABLED = True
        queue_runtime.AUTO_JOIN_CHAT_ID = 300
        queue_runtime.AUTO_JOIN_USER_FIRST_NAME = "Sergey"
        queue_runtime.AUTO_JOIN_USER_USERNAME = "shorinss"
        queue_runtime.AUTO_JOIN_TTL_HOURS = 24

        queue_runtime.register_pending_rule(300, 7, None)
        key = (300, 7)
        queue_runtime._pending_rules[key].created_at = datetime.utcnow() - timedelta(hours=25)
        queue_runtime.cleanup_expired_rules()
        assert queue_runtime.get_pending_rule(300, 7) is None
    finally:
        queue_runtime.AUTO_JOIN_ENABLED = old_enabled
        queue_runtime.AUTO_JOIN_CHAT_ID = old_chat_id
        queue_runtime.AUTO_JOIN_USER_FIRST_NAME = old_first
        queue_runtime.AUTO_JOIN_USER_USERNAME = old_username
        queue_runtime.AUTO_JOIN_TTL_HOURS = old_ttl
        _reset_runtime_state()

