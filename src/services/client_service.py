# Copyright 2022 aaaaaaaalesha

from typing import Tuple

STATUS_OK = 0
STATUS_ALREADY_IN = 1
STATUS_NO_QUEUERS = 2
STATUS_ONE_QUEUER = 3
STATUS_NOT_QUEUER = 4
STATUS_NO_AFTER = 5


def queue_contains_user(queue_text: str, first_name: str, username: str) -> bool:
    lines = queue_text.split('\n')
    match_str = f"{first_name} (@{username})"
    for i in range(1, len(lines)):
        if lines[i].rfind(match_str) != -1:
            return True
    return False


def maybe_insert_user_at_position(
    queue_text: str,
    first_name: str,
    username: str,
    target_pos: int
) -> Tuple[str, bool]:
    lines = queue_text.split('\n')
    if queue_contains_user(queue_text, first_name, username):
        return queue_text, False

    queue_size = len(lines) - 1
    if queue_size < target_pos - 1:
        return queue_text, False

    insert_at = max(1, min(target_pos, queue_size + 1))
    match_str = f"{first_name} (@{username})"
    lines.insert(insert_at, f"{insert_at}. {match_str}")

    for i in range(insert_at + 1, len(lines)):
        prefix_end = lines[i].find(". ")
        if prefix_end == -1:
            continue
        lines[i] = f"{i}. {lines[i][prefix_end + 2:]}"

    return '\n'.join(lines), True


async def add_queuer_text(old_text: str, first_name: str, username: str) -> Tuple[str, int]:
    lines = old_text.split('\n')

    match_str = f"{first_name} (@{username})"
    for i in range(1, len(lines)):
        if lines[i].rfind(match_str) != -1:
            return str(), STATUS_ALREADY_IN

    lines.append(f"{len(lines)}. {match_str}")

    return '\n'.join(lines), STATUS_OK


async def delete_queuer_text(old_text: str, first_name: str, username: str) -> Tuple[str, int]:
    lines = old_text.split('\n')

    match_str = f"{first_name} (@{username})"
    if len(lines) == 1:
        return str(), STATUS_NO_QUEUERS
    else:
        index_changer = -1
        for i in range(1, len(lines)):
            if lines[i].rfind(match_str) != -1:
                lines.pop(i)
                index_changer = i
                break

        if index_changer == -1:
            return str(), STATUS_NOT_QUEUER

        # If queuer is last in queue.
        if index_changer == len(lines):
            return '\n'.join(lines), STATUS_OK

        for i in range(index_changer, len(lines)):
            lines[i] = lines[i].replace(f"{i + 1}. ", f"{i}. ", 1)

    return '\n'.join(lines), STATUS_OK


async def skip_ahead(old_text: str, first_name: str, username: str) -> Tuple[str, int]:
    lines = old_text.split('\n')

    if len(lines) == 1:
        return str(), STATUS_NO_QUEUERS

    if len(lines) == 2:
        return str(), STATUS_ONE_QUEUER

    index_changer = -1
    match_str = f"{first_name} (@{username})"
    for i in range(1, len(lines)):
        if lines[i].rfind(match_str) != -1:
            if i == len(lines) - 1:
                return str(), STATUS_NO_AFTER
            index_changer = i
            break

    if index_changer == -1:
        return str(), STATUS_NOT_QUEUER

    lines[index_changer] = lines[index_changer].replace(f"{index_changer}. ", f"{index_changer + 1}. ", 1)
    lines[index_changer + 1] = lines[index_changer + 1].replace(f"{index_changer + 1}. ", f"{index_changer}. ", 1)

    # Swap.
    lines[index_changer], lines[index_changer + 1] = lines[index_changer + 1], lines[index_changer]

    return '\n'.join(lines), STATUS_OK


async def push_tail(old_text: str, first_name: str, username: str) -> Tuple[str, int]:
    lines = old_text.split('\n')

    if len(lines) == 1:
        return str(), STATUS_NO_QUEUERS

    if len(lines) == 2:
        return str(), STATUS_ONE_QUEUER

    index_changer = -1
    del_queuer = str()

    match_str = f"{first_name} (@{username})"
    for i in range(1, len(lines)):
        if lines[i].rfind(match_str) != -1:
            if i + 1 == len(lines):
                return str(), STATUS_NO_AFTER
            del_queuer = lines.pop(i)
            index_changer = i
            break

    if index_changer == -1:
        return str(), STATUS_NOT_QUEUER

    for i in range(index_changer, len(lines)):
        lines[i] = lines[i].replace(f"{i + 1}. ", f"{i}. ", 1)

    lines.append(del_queuer.replace(f"{index_changer}. ", f"{len(lines)}. ", 1))

    return '\n'.join(lines), STATUS_OK
