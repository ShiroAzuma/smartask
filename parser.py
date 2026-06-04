"""
parser.py — парсинг естественных дат и правил повторения на русском.
"""

import re
import logging
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

import dateparser

from config import TIMEZONE

logger = logging.getLogger(__name__)
_TZ = ZoneInfo(TIMEZONE)

# ── Настройки dateparser ──────────────────────────────────────────────────────
_DATEPARSER_SETTINGS = {
    "LANGUAGES": ["ru"],
    "PREFER_DAY_OF_MONTH": "first",
    "PREFER_DATES_FROM": "future",
    "TIMEZONE": TIMEZONE,
    "RETURN_AS_TIMEZONE_AWARE": False,
}

# ── Паттерны для выделения временных выражений из текста ─────────────────────
_TIME_PATTERNS: list[str] = [
    r"(через\s+\d+\s+\w+)",
    r"(завтра(?:\s+в\s+\d{1,2}[:.]\d{2})?)",
    r"(сегодня(?:\s+в\s+\d{1,2}[:.]\d{2})?)",
    r"(послезавтра(?:\s+в\s+\d{1,2}[:.]\d{2})?)",
    r"(\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)(?:\s+в\s+\d{1,2}[:.]\d{2})?)",
    r"(до\s+\d{1,2}[:.]\d{2})",
    r"(в\s+\d{1,2}[:.]\d{2})",
    r"(\d{1,2}\.\d{2}(?:\.\d{4})?(?:\s+в\s+\d{1,2}[:.]\d{2})?)",
]
_TIME_RE = re.compile("|".join(_TIME_PATTERNS), re.IGNORECASE)

# ── Паттерны для повторяющихся правил ────────────────────────────────────────
_RECURRENCE_MAP: list[tuple[re.Pattern, str]] = [
    # каждый день в HH:MM
    (re.compile(r"каждый\s+день\s+в\s+(\d{1,2})[:.:](\d{2})", re.I), "daily:{h}:{m}"),
    # каждое утро / каждый вечер
    (re.compile(r"каждое\s+утро", re.I), "daily:9:00"),
    (re.compile(r"каждый\s+вечер", re.I), "daily:20:00"),
    # по понедельникам/вторникам/...
    (re.compile(r"по\s+(понедельникам|вторникам|средам|четвергам|пятницам|субботам|воскресеньям)\s+в\s+(\d{1,2})[:.:](\d{2})", re.I), "weekly:{wd}:{h}:{m}"),
    # каждую неделю в ... (без дня — понедельник по умолчанию)
    (re.compile(r"каждую\s+неделю\s+в\s+(\d{1,2})[:.:](\d{2})", re.I), "weekly:mon:{h}:{m}"),
    # каждый час
    (re.compile(r"каждый\s+час", re.I), "hourly"),
]

_WEEKDAY_RU: dict[str, str] = {
    "понедельникам": "mon",
    "вторникам": "tue",
    "средам": "wed",
    "четвергам": "thu",
    "пятницам": "fri",
    "субботам": "sat",
    "воскресеньям": "sun",
}


def now_local() -> datetime:
    return datetime.now(_TZ).replace(tzinfo=None)


def extract_deadline(text: str) -> tuple[Optional[datetime], str]:
    """
    Возвращает (deadline, clean_text), где clean_text — сообщение без временного выражения.
    deadline — datetime или None, если время не найдено.
    """
    match = _TIME_RE.search(text)
    if not match:
        return None, text.strip()

    time_expr = match.group(0)
    clean = _TIME_RE.sub("", text).strip(" ,.\u2014-")

    # Нормализуем «до 20:00» → «сегодня в 20:00»
    normalized = re.sub(r"^до\s+", "сегодня в ", time_expr, flags=re.I)

    parsed = dateparser.parse(normalized, settings=_DATEPARSER_SETTINGS)
    if parsed is None:
        logger.warning("dateparser не распознал: %r", normalized)
        return None, text.strip()

    # Если дата в прошлом и это время без даты — переносим на завтра
    if parsed < now_local():
        if re.match(r"^(в\s+|до\s+)\d", normalized, re.I):
            parsed += timedelta(days=1)

    return parsed, clean


def extract_recurrence(text: str) -> tuple[Optional[str], str]:
    """
    Возвращает (recurrence_rule, clean_text).
    recurrence_rule — строка-правило или None.
    """
    for pattern, template in _RECURRENCE_MAP:
        m = pattern.search(text)
        if m:
            clean = pattern.sub("", text).strip(" ,.\u2014-")
            groups = m.groups()
            if template == "daily:{h}:{m}":
                rule = f"daily:{int(groups[0]):02d}:{groups[1]}"
            elif template.startswith("weekly:{wd}"):
                wd_key = groups[0].lower()
                wd = _WEEKDAY_RU.get(wd_key, "mon")
                rule = f"weekly:{wd}:{int(groups[1]):02d}:{groups[2]}"
            elif template == "weekly:mon:{h}:{m}":
                rule = f"weekly:mon:{int(groups[0]):02d}:{groups[1]}"
            else:
                rule = template
            return rule, clean
    return None, text.strip()


def next_recurrence_dt(rule: str, base: Optional[datetime] = None) -> Optional[datetime]:
    """
    Вычислить следующий datetime для правила повторения.
    Используется шедулером для создания следующего напоминания.
    """
    now = base or now_local()
    parts = rule.split(":")

    if parts[0] == "daily" and len(parts) == 3:
        h, m = int(parts[1]), int(parts[2])
        candidate = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate

    if parts[0] == "weekly" and len(parts) == 4:
        wd_map = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}
        target_wd = wd_map.get(parts[1], 0)
        h, m = int(parts[2]), int(parts[3])
        days_ahead = (target_wd - now.weekday()) % 7
        candidate = (now + timedelta(days=days_ahead)).replace(
            hour=h, minute=m, second=0, microsecond=0
        )
        if candidate <= now:
            candidate += timedelta(weeks=1)
        return candidate

    if parts[0] == "hourly":
        return now + timedelta(hours=1)

    return None


def human_readable_deadline(dt: datetime) -> str:
    """Форматировать datetime в читаемую строку."""
    now = now_local()
    delta = dt - now
    if delta.total_seconds() < 60:
        return "через минуту"
    if delta.days == 0:
        return f"сегодня в {dt:%H:%M}"
    if delta.days == 1:
        return f"завтра в {dt:%H:%M}"
    return dt.strftime("%-d %B в %H:%M")
