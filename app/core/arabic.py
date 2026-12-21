import calendar
import re
from datetime import date
from typing import Callable

from app.core.base import ClarificationNeeded


ARABIC_MONTHS: dict[str, int] = {
    "يناير": 1,
    "جانفي": 1,
    "كانون الثاني": 1,
    "فبراير": 2,
    "فيفري": 2,
    "شباط": 2,
    "مارس": 3,
    "آذار": 3,
    "اذار": 3,
    "ابريل": 4,
    "أبريل": 4,
    "افريل": 4,
    "نيسان": 4,
    "مايو": 5,
    "ماي": 5,
    "أيار": 5,
    "ايار": 5,
    "يونيو": 6,
    "جوان": 6,
    "حزيران": 6,
    "يوليو": 7,
    "جويلية": 7,
    "تموز": 7,
    "اغسطس": 8,
    "أغسطس": 8,
    "اوت": 8,
    "آب": 8,
    "سبتمبر": 9,
    "أيلول": 9,
    "ايلول": 9,
    "اكتوبر": 10,
    "أكتوبر": 10,
    "تشرين الاول": 10,
    "نوفمبر": 11,
    "تشرين الثاني": 11,
    "ديسمبر": 12,
    "كانون الاول": 12,
}


def normalize_arabic_numbers(text: str) -> str:
    return text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


def normalize_name(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[\u064b-\u065f\u0670]", "", value)
    value = value.replace("ـ", "")
    value = value.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    value = value.replace("ى", "ي")
    value = re.sub(r"\s+", " ", value)
    return value


def extract_explicit_year(message: str) -> int | None:
    text = normalize_arabic_numbers(message)
    match = re.search(r"(?<!\d)(20\d{2})(?!\d)", text)
    return int(match.group(1)) if match else None


def _month_range_dates(year: int, start_month: int, end_month: int) -> dict[str, str]:
    last_day = calendar.monthrange(year, end_month)[1]
    return {
        "date_from": date(year, start_month, 1).isoformat(),
        "date_to": date(year, end_month, last_day).isoformat(),
    }


def _resolve_year(text: str, latest_year_fn: Callable[[], int | None] | None) -> int:
    year = extract_explicit_year(text)
    if year is not None:
        return year
    if latest_year_fn is not None:
        latest = latest_year_fn()
        if latest is not None:
            return latest
    raise ClarificationNeeded("لا توجد سنة متاحة في قاعدة البيانات.")


def extract_date_range(
    message: str,
    latest_year_fn: Callable[[], int | None] | None = None,
) -> dict[str, str]:
    """Deterministically extract month ranges, single months, or Arabic month names."""
    text = normalize_arabic_numbers(message)

    # 1) Numeric month range: "من شهر 1 إلى 3" / "من 1 حتى 3" / "بين شهري 8 و 10"
    range_match = re.search(
        r"(?:من\s+(?:شهر\s+)?(\d{1,2})\s+(?:إلى|الى|حتى|لغاية)\s+(?:شهر\s+)?(\d{1,2})"
        r"|بين\s+(?:شهري|شهرين|شهر)\s+(\d{1,2})\s+(?:و|إلى|الى|حتى)\s+(?:شهر\s+)?(\d{1,2}))",
        text,
    )
    if range_match:
        start_month = int(range_match.group(1) or range_match.group(3))
        end_month = int(range_match.group(2) or range_match.group(4))
        if 1 <= start_month <= 12 and 1 <= end_month <= 12:
            if start_month > end_month:
                raise ClarificationNeeded("شهر البداية يجب ألا يكون بعد شهر النهاية.")
            return _month_range_dates(_resolve_year(text, latest_year_fn), start_month, end_month)

    # 2) Single numeric month: "لشهر 2" / "في شهر 2" / "شهر 2"
    single_match = re.search(r"(?:لشهر|في\s+شهر|شهر)\s+(\d{1,2})(?!\d)", text)
    if single_match:
        month = int(single_match.group(1))
        if 1 <= month <= 12:
            return _month_range_dates(_resolve_year(text, latest_year_fn), month, month)

    # 3) Arabic month name (single or range): "في فبراير" / "من يناير إلى مارس"
    norm_text = normalize_name(text)
    sorted_months = sorted(
        ((normalize_name(name), num) for name, num in ARABIC_MONTHS.items()),
        key=lambda item: len(item[0]),
        reverse=True,
    )
    found: list[tuple[int, int]] = []
    for norm_name, num in sorted_months:
        match = re.search(rf"(?<!\w){re.escape(norm_name)}(?!\w)", norm_text)
        if match:
            found.append((match.start(), num))
    if found:
        found.sort(key=lambda item: item[0])
        months_ordered = [num for _, num in found]
        if len(months_ordered) >= 2 and re.search(r"(?:من\s+.*?(?:الى|حتى|لغاية))", norm_text):
            start_m, end_m = months_ordered[0], months_ordered[1]
            if start_m > end_m:
                raise ClarificationNeeded("شهر البداية يجب ألا يكون بعد شهر النهاية.")
            return _month_range_dates(_resolve_year(text, latest_year_fn), start_m, end_m)
        month = months_ordered[0]
        return _month_range_dates(_resolve_year(text, latest_year_fn), month, month)

    return {}


def apply_default_year(
    arguments: dict,
    user_message: str,
    latest_year_fn: Callable[[], int | None],
) -> dict:
    if extract_explicit_year(user_message) is not None:
        return arguments
    if not arguments.get("date_from") and not arguments.get("date_to"):
        return arguments

    latest_year = latest_year_fn()
    if latest_year is None:
        raise ClarificationNeeded("لا توجد فواتير متاحة في قاعدة البيانات.")

    for key in ("date_from", "date_to"):
        value = arguments.get(key)
        if value:
            parsed = date.fromisoformat(value)
            arguments[key] = parsed.replace(year=latest_year).isoformat()
    return arguments
