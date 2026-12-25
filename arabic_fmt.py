"""Arabic pluralization and time/page formatting helpers (inspired by trackerV3.pyw)."""

from __future__ import annotations

ARABIC_DAYS: dict[str, str] = {
    "Saturday": "السبت",
    "Sunday": "الأحد",
    "Monday": "الإثنين",
    "Tuesday": "الثلاثاء",
    "Wednesday": "الأربعاء",
    "Thursday": "الخميس",
    "Friday": "الجمعة",
}


def format_arabic_time(seconds: float) -> str:
    """Format a duration in seconds using natural Arabic dual/plural grammar."""
    minutes = int(max(0, seconds) // 60)
    hours = minutes // 60
    rem_minutes = minutes % 60

    if hours == 0 and rem_minutes == 0:
        return "أقل من دقيقة"

    parts: list[str] = []
    if hours == 1:
        parts.append("ساعة")
    elif hours == 2:
        parts.append("ساعتين")
    elif 3 <= hours <= 10:
        parts.append(f"{hours} ساعات")
    elif hours > 10:
        parts.append(f"{hours} ساعة")

    if rem_minutes == 1:
        parts.append("دقيقة")
    elif rem_minutes == 2:
        parts.append("دقيقتين")
    elif 3 <= rem_minutes <= 10:
        parts.append(f"{rem_minutes} دقائق")
    elif rem_minutes > 10:
        parts.append(f"{rem_minutes} دقيقة")

    return " و ".join(parts) if parts else "أقل من دقيقة"


def format_arabic_pages(pages: int) -> str:
    """Format a page count using natural Arabic dual/plural grammar."""
    count = max(0, int(pages))
    if count == 0:
        return "0 صفحة"
    if count == 1:
        return "صفحة واحدة"
    if count == 2:
        return "صفحتين"
    if 3 <= count <= 10:
        return f"{count} صفحات"
    return f"{count} صفحة"
