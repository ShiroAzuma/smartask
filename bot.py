"""
bot.py — точка входа. Запуск: python bot.py
"""

import asyncio
import logging
import sys
from logging.handlers import RotatingFileHandler

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

import database as db
from handlers import (
    cmd_start,
    cmd_help,
    cmd_list,
    cmd_done,
    cmd_delete,
    handle_text,
    handle_callback,
)
from scheduler import create_scheduler
from config import BOT_TOKEN, LOG_FILE, LOG_LEVEL


# ──────────────────────────── Логирование ────────────────────────────────────

def setup_logging() -> None:
    level = getattr(logging, LOG_LEVEL.upper(), logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")

    # Консоль
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(fmt)

    # Ротируемый файл (5 МБ × 3 резервных)
    file_handler = RotatingFileHandler(LOG_FILE, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    file_handler.setFormatter(fmt)

    logging.basicConfig(level=level, handlers=[stream_handler, file_handler])
    # Убираем спам от httpx / apscheduler
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)


logger = logging.getLogger(__name__)


# ──────────────────────────── Главная функция ────────────────────────────────

async def main() -> None:
    setup_logging()
    db.init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    # Команды
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("list", cmd_list))
    app.add_handler(CommandHandler("done", cmd_done))
    app.add_handler(CommandHandler("delete", cmd_delete))

    # Свободный текст
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    # Inline-кнопки
    app.add_handler(CallbackQueryHandler(handle_callback))

    # Шедулер
    scheduler = create_scheduler(app.bot)
    scheduler.start()
    logger.info("Шедулер запущен.")

    logger.info("Бот запускается...")
    try:
        await app.initialize()
        await app.start()
        await app.updater.start_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)
        logger.info("Бот запущен. Ожидание сообщений...")
        # Держим event loop активным
        await asyncio.Event().wait()
    finally:
        scheduler.shutdown(wait=False)
        await app.updater.stop()
        await app.stop()
        await app.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
