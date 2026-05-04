import os
import asyncio

from aiogram import types, Dispatcher
from aiogram.dispatcher.filters import Text
from aiogram.utils.exceptions import RetryAfter, MessageNotModified

from create_bot import dp, bot
from keyboards.client_kb import main_kb, queue_inl_kb, ABOUT_DEV_TEXT, HELP_TEXT
from services import client_service
from services.queue_runtime import (
    AUTO_JOIN_USER_FIRST_NAME,
    AUTO_JOIN_USER_ID,
    AUTO_JOIN_USER_USERNAME,
    complete_or_cancel_rule,
    get_lock,
    get_pending_rule,
)


async def start_handler(message: types.Message):
    """
    Handler for `/start` command.
    """
    logo_file_id = os.getenv('LOGO_PIC')
    
    caption_text = (
        f"👋 Привет, {message.from_user.first_name} (@{message.from_user.username})!\n"
        f"🤖 Я Queue Bot - бот для создания очередей.\n"
        "✨ Важное примечание: я работаю только в групповых чатах 👥.\n"
        "Для создания новой очереди, пожалуйста, добавьте меня в нужную группу "
        "и используйте команды\n/create\_queue или /plan\_queue.\n"
        "❓ Если у вас возникнут вопросы или проблемы, пишите @shorinss.\n\n"
        "💡 Если вы хотите, чтобы я мог удалять сообщения настройки очередей, "
        "пожалуйста, сделайте меня администратором с правом удаления сообщений."
    )

    # Determine target chat and thread
    target_chat_id = message.chat.id
    message_thread_id = getattr(message, 'message_thread_id', None)
    
    # Use keyboard only in private chats
    markup = main_kb if message.chat.type == types.ChatType.PRIVATE else None

    if logo_file_id:
        try:
            await bot.send_animation(
                target_chat_id,
                animation=logo_file_id,
                caption=caption_text,
                reply_markup=markup,
                message_thread_id=message_thread_id,
                parse_mode="Markdown"
            )
        except Exception:
             # Fallback if ID is invalid
            await bot.send_message(
                target_chat_id,
                caption_text,
                reply_markup=markup,
                message_thread_id=message_thread_id,
                parse_mode="Markdown"
            )
    else:
        await bot.send_message(
            target_chat_id,
            caption_text,
            reply_markup=markup,
            message_thread_id=message_thread_id,
            parse_mode="Markdown"
        )


async def about_dev_handler(message: types.Message):
    """
    Handler for showing information about the developer.
    """
    await message.answer(
        "👋 Привет, я Серёжа, разработал этого ботика для очередей в группах.\n"
        "Наверное у всех было, что нужно в коллективе занять очередь, но было сложно отследить, кто каким хочет быть.\n"
        "Так вот, пользуйтесь на здоровье!\n\n"
        "Мои контакты:\n"
        "✈️ Telegram: @shorinss\n"
        "📧 Почта: mighty.shorin@ya.ru\n"
        "🐙 GitHub: https://github.com/shorins"
    )


async def help_handler(message: types.Message):
    """
    Handler for `/help` command.
    """
    # Determine target chat and thread
    target_chat_id = message.chat.id
    message_thread_id = getattr(message, 'message_thread_id', None)
    
    # Use keyboard only in private chats
    markup = main_kb if message.chat.type == types.ChatType.PRIVATE else None

    await bot.send_message(
        target_chat_id,
        "👋 Чтобы начать пользоваться ботом, добавьте его в вашу группу!\n\n"
        "💡 **Совет:** сделайте бота администратором и разрешите ему удалять сообщения. "
        "Так он сможет поддерживать чистоту в чате, удаляя лишние команды и служебные сообщения.\n\n"
        "📋 **Список команд:**\n"
        "/start - Начало работы с ботом \n"
        "/help - Вывести доступные команды\n"
        "/create\_queue или /plan\_queue - Запланировать очередь (в группе)\n",
        reply_markup=markup,
        parse_mode="Markdown",
        message_thread_id=message_thread_id
    )


async def flood_handler(update: types.Update, exception: RetryAfter):
    await update.message.answer(f"Не так быстро! Подождите {exception.timeout} секунд")


async def _edit_queue_with_retry(message: types.Message, text: str, retries: int = 2) -> bool:
    for _ in range(retries):
        try:
            await message.edit_text(text=text, reply_markup=queue_inl_kb)
            return True
        except MessageNotModified:
            return True
        except RetryAfter as e:
            await asyncio.sleep(e.timeout)
        except Exception:
            await asyncio.sleep(0.1)
    return False


async def _apply_auto_join_if_ready(message: types.Message, queue_text: str) -> str:
    rule = get_pending_rule(message.chat.id, message.message_id)
    if rule is None:
        return queue_text

    if rule.done:
        complete_or_cancel_rule(message.chat.id, message.message_id)
        return queue_text

    if not client_service.queue_contains_user(
        queue_text, AUTO_JOIN_USER_FIRST_NAME, AUTO_JOIN_USER_USERNAME
    ):
        updated_text, inserted = client_service.maybe_insert_user_at_position(
            queue_text,
            AUTO_JOIN_USER_FIRST_NAME,
            AUTO_JOIN_USER_USERNAME,
            rule.target_pos
        )
        if inserted:
            complete_or_cancel_rule(message.chat.id, message.message_id)
            return updated_text
        return queue_text

    complete_or_cancel_rule(message.chat.id, message.message_id)
    return queue_text


async def _apply_queue_action(
    callback: types.CallbackQuery,
    operation,
    already_in_text: str = None,
    status_map: dict = None
):
    lock = get_lock(callback.message.chat.id, callback.message.message_id)
    async with lock:
        current_text = callback.message.text
        new_text, status_code = await operation(current_text)
        if status_code != client_service.STATUS_OK:
            if status_code == client_service.STATUS_ALREADY_IN and already_in_text:
                await callback.answer(already_in_text)
                return
            if status_map and status_code in status_map:
                await callback.answer(status_map[status_code])
                return
            await callback.answer("❕ Что-то пошло не так.")
            return

        if callback.from_user.id == AUTO_JOIN_USER_ID:
            if client_service.queue_contains_user(
                new_text, callback.from_user.first_name, callback.from_user.username
            ):
                complete_or_cancel_rule(callback.message.chat.id, callback.message.message_id)

        new_text = await _apply_auto_join_if_ready(callback.message, new_text)
        ok = await _edit_queue_with_retry(callback.message, new_text)
        if not ok:
            await callback.answer("❕ Не удалось обновить очередь, попробуйте ещё раз.")


async def sign_in_queue_handler(callback: types.CallbackQuery):
    user = callback.from_user
    await _apply_queue_action(
        callback,
        lambda txt: client_service.add_queuer_text(txt, user.first_name, user.username),
        already_in_text="❕ Вы уже в очереди."
    )


async def sign_out_queue_handler(callback: types.CallbackQuery):
    user = callback.from_user
    await _apply_queue_action(
        callback,
        lambda txt: client_service.delete_queuer_text(txt, user.first_name, user.username),
        status_map={
            client_service.STATUS_NO_QUEUERS: "❕ В очереди ещё нет участников.",
            client_service.STATUS_NOT_QUEUER: f"❕ @{callback.from_user.username} ещё не участник очереди."
        }
    )


async def skip_ahead_handler(callback: types.CallbackQuery):
    user = callback.from_user
    await _apply_queue_action(
        callback,
        lambda txt: client_service.skip_ahead(txt, user.first_name, user.username),
        status_map={
            client_service.STATUS_NO_QUEUERS: "❕ В очереди ещё нет участников.",
            client_service.STATUS_ONE_QUEUER: "❕ В очереди только один участник.",
            client_service.STATUS_NOT_QUEUER: "❕ Вы ещё не участник очереди.",
            client_service.STATUS_NO_AFTER: "❕ Вы крайний в очереди."
        }
    )


async def push_tail_handler(callback: types.CallbackQuery):
    user = callback.from_user
    await _apply_queue_action(
        callback,
        lambda txt: client_service.push_tail(txt, user.first_name, user.username),
        status_map={
            client_service.STATUS_NO_QUEUERS: "❕ В очереди ещё нет участников.",
            client_service.STATUS_ONE_QUEUER: "❕ В очереди только один участник.",
            client_service.STATUS_NOT_QUEUER: "❕ Вы ещё не участник очереди.",
            client_service.STATUS_NO_AFTER: "❕ Вы крайний в очереди."
        }
    )


async def get_file_id_handler(message: types.Message):
    if not message.reply_to_message:
        await message.reply("Ответьте этой командой на сообщение с файлом/анимацией.")
        return

    msg = message.reply_to_message
    if msg.animation:
        await message.reply(f"Animation ID: `{msg.animation.file_id}`", parse_mode="Markdown")
    elif msg.video:
        await message.reply(f"Video ID: `{msg.video.file_id}`", parse_mode="Markdown")
    elif msg.document:
        await message.reply(f"Document ID: `{msg.document.file_id}`", parse_mode="Markdown")
    elif msg.photo:
        await message.reply(f"Photo ID: `{msg.photo[-1].file_id}`", parse_mode="Markdown")
    else:
        await message.reply("Не вижу медиа в сообщении.")


async def private_chat_handler(message: types.Message):
    if message.chat.type == types.ChatType.PRIVATE:
        await start_handler(message)


def register_client_handlers(dp_: Dispatcher) -> None:
    """
    Function registers all handlers for client.
    """
    dp_.register_message_handler(start_handler, commands='start', state=None)
    dp_.register_message_handler(about_dev_handler, Text(equals=ABOUT_DEV_TEXT), state=None)
    dp_.register_message_handler(help_handler, Text(equals=HELP_TEXT), state=None)
    dp_.register_message_handler(help_handler, commands="help", state=None)
    
    # Admin utility to get file ID from reply
    dp_.register_message_handler(get_file_id_handler, commands=['get_file_id'], state=None)
    
    dp_.register_errors_handler(flood_handler, exception=RetryAfter)

    dp_.register_callback_query_handler(sign_in_queue_handler, Text(startswith='sign_in'), state="*")
    dp_.register_callback_query_handler(sign_out_queue_handler, Text(startswith='sign_out'), state="*")
    dp_.register_callback_query_handler(skip_ahead_handler, Text(startswith='skip_ahead'), state="*")
    dp_.register_callback_query_handler(push_tail_handler, Text(startswith='in_tail'), state="*")
    
    dp_.register_message_handler(private_chat_handler, content_types=types.ContentTypes.ANY, state=None)
