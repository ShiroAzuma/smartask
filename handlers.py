"""
handlers.py — все обработчики команд и сообщений Telegram-бота.
"""

import logging
import re
from datetime import timedelta

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

import database as db
from parser import extract_deadline, extract_recurrence, human_readable_deadline, now_local
from config import ALLOWED_USER_ID

logger = logging.getLogger(__name__)


# ──────────────────────────── Утилиты ────────────────────────────────────────

def _is_allowed(update: Update) -> bool:
    """Разрешать сообщения только от заданного пользователя."""
    if ALLOWED_USER_ID == 0:
        return True  # если не задан — разрешаем всем (небезопасно для прода)
    user = update.effective_user
    return user is not None and user.id == ALLOWED_USER_ID


async def _deny(update: Update) -> None:
    await update.message.reply_text("⛔ Нет доступа.")


def _task_line(row, index: int) -> str:
    """Одна строка задачи для списка."""
    deadline_str = ""
    if row["deadline"]:
        from datetime import datetime
        dt = datetime.fromisoformat(row["deadline"])
        deadline_str = f"  ·  {human_readable_deadline(dt)}"
    priority_icon = {1: "🔴", 2: "🟡", 3: "🟢"}.get(row["priority"], "🟡")
    recur_icon = " 🔁" if row["recurrence"] else ""
    return f"{index}. {priority_icon} {row['text']}{deadline_str}{recur_icon}"


# ──────────────────────────── Команды ────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return await _deny(update)
    await update.message.reply_text(
        "👋 *Привет! Я твой личный планировщик.*\n\n"
        "Просто напиши задачу — я разберу дату и напомню.\n\n"
        "*Команды:*\n"
        "/list — список задач\n"
        "/done N — отметить выполненной\n"
        "/delete N — удалить задачу\n"
        "/help — подробная справка",
        parse_mode="Markdown",
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return await _deny(update)
    await update.message.reply_text(
        "📖 *Справка*\n\n"
        "*Примеры задач:*\n"
        "• Купить молоко до 20:00\n"
        "• Сделать отчёт через 2 часа\n"
        "• Позвонить маме завтра в 19:00\n"
        "• Напомни каждый вторник в 10:00 созвон\n"
        "• Зарядить ноутбук каждый день в 22:00\n\n"
        "*Команды:*\n"
        "/list — все незавершённые задачи\n"
        "/done 3 — отметить задачу #3 выполненной\n"
        "/delete 3 — удалить задачу #3\n\n"
        "*Приоритеты:*\n"
        "Добавь !1 (высокий), !2 (средний), !3 (низкий) в конец сообщения",
        parse_mode="Markdown",
    )


async def cmd_list(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return await _deny(update)
    tasks = db.list_pending_tasks()
    if not tasks:
        await update.message.reply_text("✅ Список задач пуст. Отличная работа!")
        return
    lines = [f"📋 *Задачи ({len(tasks)}):*\n"]
    for i, row in enumerate(tasks, start=1):
        lines.append(_task_line(row, i))
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_done(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return await _deny(update)
    args = context.args
    if not args or not args[0].isdigit():
        await update.message.reply_text("Использование: /done <номер задачи>")
        return
    # Переводим порядковый номер → id в базе
    tasks = db.list_pending_tasks()
    idx = int(args[0]) - 1
    if idx < 0 or idx >= len(tasks):
        await update.message.reply_text("❌ Задача с таким номером не найдена.")
        return
    task_id = tasks[idx]["id"]
    if db.mark_task_done(task_id):
        await update.message.reply_text(f"✅ Задача #{args[0]} выполнена!")
    else:
        await update.message.reply_text("❌ Не удалось отметить задачу.")


async def cmd_delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _is_allowed(update):
        return await _deny(update)
    args = context.args
    if not args or not args[0].isdigit():
        await update.message.reply_text("Использование: /delete <номер задачи>")
        return
    tasks = db.list_pending_tasks()
    idx = int(args[0]) - 1
    if idx < 0 or idx >= len(tasks):
        await update.message.reply_text("❌ Задача с таким номером не найдена.")
        return
    task_id = tasks[idx]["id"]
    if db.delete_task(task_id):
        await update.message.reply_text(f"🗑 Задача #{args[0]} удалена.")
    else:
        await update.message.reply_text("❌ Не удалось удалить задачу.")


# ──────────────────────────── Свободный текст ────────────────────────────────

_PRIORITY_RE = re.compile(r"!([123])\s*$")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Парсим свободный текст и создаём задачу."""
    if not _is_allowed(update):
        return await _deny(update)

    text = update.message.text.strip()

    # Ярлык «выполнено N»
    done_match = re.match(r"^(выполнено|готово|done)\s+(\d+)$", text, re.I)
    if done_match:
        context.args = [done_match.group(2)]
        return await cmd_done(update, context)

    # Приоритет
    priority = 2
    pm = _PRIORITY_RE.search(text)
    if pm:
        priority = int(pm.group(1))
        text = _PRIORITY_RE.sub("", text).strip()

    # Повторяющееся правило
    recurrence, text = extract_recurrence(text)

    # Дедлайн
    deadline, task_text = extract_deadline(text)

    if not task_text:
        task_text = text  # на случай если всё срезалось

    # Создаём задачу
    task_id = db.create_task(
        text=task_text,
        deadline=deadline,
        priority=priority,
        recurrence=recurrence,
    )

    # Создаём напоминание
    reminder_dt = None
    if deadline:
        # Напоминание за 15 минут до дедлайна (или сразу, если меньше 15 мин)
        remind_at = deadline - timedelta(minutes=15)
        if remind_at < now_local():
            remind_at = deadline
        db.create_reminder(task_id, remind_at)
        reminder_dt = remind_at
    elif recurrence:
        # Первое напоминание по правилу повторения
        from parser import next_recurrence_dt
        next_dt = next_recurrence_dt(recurrence)
        if next_dt:
            db.create_reminder(task_id, next_dt)
            reminder_dt = next_dt

    # Формируем ответ
    parts = [f"✅ *Задача создана* (#{task_id})\n\n_{task_text}_"]
    if deadline:
        parts.append(f"\n⏰ Дедлайн: {human_readable_deadline(deadline)}")
    if recurrence:
        parts.append(f"\n🔁 Повторение: `{recurrence}`")
    if reminder_dt and reminder_dt != deadline:
        parts.append(f"\n🔔 Напоминание: {human_readable_deadline(reminder_dt)}")

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Выполнено", callback_data=f"done:{task_id}"),
            InlineKeyboardButton("🕒 Отложить на 1ч", callback_data=f"snooze:{task_id}"),
        ]
    ])
    await update.message.reply_text(
        "".join(parts), parse_mode="Markdown", reply_markup=keyboard
    )


# ──────────────────────────── Callback-кнопки ────────────────────────────────

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    data = query.data  # e.g. "done:5" or "snooze:5"
    action, task_id_str = data.split(":", 1)
    task_id = int(task_id_str)

    if action == "done":
        if db.mark_task_done(task_id):
            await query.edit_message_text(
                query.message.text + "\n\n✅ *Выполнено!*", parse_mode="Markdown"
            )
        else:
            await query.answer("Уже выполнено или удалено.")

    elif action == "snooze":
        task = db.get_task(task_id)
        if task and task["status"] == "pending":
            snooze_dt = now_local() + timedelta(hours=1)
            db.create_reminder(task_id, snooze_dt)
            await query.edit_message_text(
                query.message.text + f"\n\n🕒 Отложено до {human_readable_deadline(snooze_dt)}",
                parse_mode="Markdown",
            )
        else:
            await query.answer("Задача уже завершена.")
