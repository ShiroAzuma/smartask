"""
scheduler.py — APScheduler, проверяющий просроченные напоминания каждую минуту.
"""

import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Bot

import database as db
from parser import next_recurrence_dt
from config import SCHEDULER_INTERVAL, ALLOWED_USER_ID

logger = logging.getLogger(__name__)


async def _check_reminders(bot: Bot) -> None:
    """Отправить все просроченные напоминания."""
    due = db.get_due_reminders()
    for row in due:
        try:
            task_text = row["task_text"]
            await bot.send_message(
                chat_id=ALLOWED_USER_ID,
                text=(
                    f"⏰ *Напоминание*\n\n"
                    f"{task_text}\n\n"
                    f"Задача #{row['task_id']}"
                ),
                parse_mode="Markdown",
            )
            db.mark_reminder_sent(row["id"])

            # Для повторяющихся задач создаём следующее напоминание
            recurrence = row["recurrence"]
            if recurrence:
                next_dt = next_recurrence_dt(recurrence, base=datetime.now())
                if next_dt:
                    db.create_reminder(row["task_id"], next_dt)
                    logger.info(
                        "Следующее напоминание для задачи #%d запланировано на %s",
                        row["task_id"],
                        next_dt,
                    )
        except Exception:
            logger.exception("Ошибка при отправке напоминания id=%d", row["id"])


def create_scheduler(bot: Bot) -> AsyncIOScheduler:
    """Создать и вернуть настроенный шедулер (не запущенный)."""
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _check_reminders,
        trigger="interval",
        seconds=SCHEDULER_INTERVAL,
        kwargs={"bot": bot},
        id="reminder_check",
        replace_existing=True,
    )
    logger.info("Шедулер создан: интервал %d сек.", SCHEDULER_INTERVAL)
    return scheduler
