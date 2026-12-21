import calendar
import re
from datetime import date, timedelta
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


SPOKEN_MONTH_NUMBERS: tuple[tuple[str, str], ...] = (
    ("اثنا عشر", "12"),
    ("اثني عشر", "12"),
    ("اتناشر", "12"),
    ("احد عشر", "11"),
    ("احداشر", "11"),
    ("عشره", "10"),
    ("تسعه", "9"),
    ("ثمانيه", "8"),
    ("تمانيه", "8"),
    ("سبعه", "7"),
    ("سته", "6"),
    ("خمسه", "5"),
    ("اربعه", "4"),
    ("ثلاثه", "3"),
    ("تلاته", "3"),
    ("اثنين", "2"),
    ("اثنان", "2"),
    ("اتنين", "2"),
    ("واحد", "1"),
)


def _normalize_month_words(text: str) -> str:
    """Convert spoken Arabic month numbers (e.g. 'شهر خمسه') to digits ('شهر 5')."""
    normalized = normalize_name(text).replace("ة", "ه")
    for word, digit in SPOKEN_MONTH_NUMBERS:
        normalized = re.sub(
            rf"((?:لشهر|شهرين|شهري|شهر|و)\s*){re.escape(word)}(?!\w)",
            rf"\g<1>{digit}",
            normalized,
        )
    return normalized


def extract_date_range(
    message: str,
    latest_year_fn: Callable[[], int | None] | None = None,
) -> dict[str, str]:
    """Deterministically extract explicit DD/MM ranges, relative periods, month ranges, single months, or Arabic month names."""
    text = _normalize_month_words(normalize_arabic_numbers(message))
    norm_text = normalize_name(text).replace("ة", "ه")
    today = date.today()

    # 0a) Explicit day/month range: "من تاريخ 1/12 الى تاريخ 15/12" or "من 1-12 إلى 15-12"
    dm_range = re.search(
        r"(?:من\s+(?:تاريخ\s+)?)(\d{1,2})\s*[/\-]\s*(\d{1,2})(?:\s*[/\-]\s*(20\d{2}))?"
        r"\s+(?:إلى|الى|الي|حتى|لغاية|لعند|لين|الين|لـ?)\s+(?:تاريخ\s+)?"
        r"(\d{1,2})\s*[/\-]\s*(\d{1,2})(?:\s*[/\-]\s*(20\d{2}))?",
        text,
    )
    if dm_range:
        d1, m1, y1 = int(dm_range.group(1)), int(dm_range.group(2)), dm_range.group(3)
        d2, m2, y2 = int(dm_range.group(4)), int(dm_range.group(5)), dm_range.group(6)
        year1 = int(y1) if y1 else _resolve_year(text, latest_year_fn)
        year2 = int(y2) if y2 else year1
        try:
            start_d = date(year1, m1, d1)
            end_d = date(year2, m2, d2)
            if start_d <= end_d:
                return {"date_from": start_d.isoformat(), "date_to": end_d.isoformat()}
        except ValueError:
            pass

    # 0b) Single explicit day/month date: "لتاريخ 21/12" or "بتاريخ 21/12/2026"
    dm_single = re.search(
        r"(?:لتاريخ|بتاريخ|تاريخ|في\s+تاريخ|يوم)\s+(\d{1,2})\s*[/\-]\s*(\d{1,2})(?:\s*[/\-]\s*(20\d{2}))?",
        text,
    )
    if dm_single:
        d1, m1, y1 = int(dm_single.group(1)), int(dm_single.group(2)), dm_single.group(3)
        year1 = int(y1) if y1 else _resolve_year(text, latest_year_fn)
        try:
            exact_d = date(year1, m1, d1)
            return {"date_from": exact_d.isoformat(), "date_to": exact_d.isoformat()}
        except ValueError:
            pass

    # 0c) Relative Arabic dates
    if re.search(r"\b(?:اليوم|لليوم)\b", norm_text):
        return {"date_from": today.isoformat(), "date_to": today.isoformat()}
    if re.search(r"\b(?:امس|البارحه|البارح)\b", norm_text):
        yday = today - timedelta(days=1)
        return {"date_from": yday.isoformat(), "date_to": yday.isoformat()}
    if re.search(r"(?:هذا\s+الاسبوع|الاسبوع\s+الحالي|الاسبوع\s+هذا)", norm_text):
        # Week starts Saturday in Libya (weekday: Mon=0..Sun=6, Sat=5)
        days_since_sat = (today.weekday() - 5) % 7
        week_start = today - timedelta(days=days_since_sat)
        return {"date_from": week_start.isoformat(), "date_to": today.isoformat()}
    if re.search(r"(?:الاسبوع\s+الماضي|الاسبوع\s+اللي\s+فات)", norm_text):
        days_since_sat = (today.weekday() - 5) % 7
        this_week_start = today - timedelta(days=days_since_sat)
        prev_start = this_week_start - timedelta(days=7)
        prev_end = this_week_start - timedelta(days=1)
        return {"date_from": prev_start.isoformat(), "date_to": prev_end.isoformat()}
    if re.search(r"(?:هذا\s+الشهر|الشهر\s+الحالي|الشهر\s+هذا)", norm_text):
        return _month_range_dates(today.year, today.month, today.month)
    if re.search(r"(?:الشهر\s+الماضي|الشهر\s+اللي\s+فات)", norm_text):
        prev_month = today.month - 1 if today.month > 1 else 12
        prev_year = today.year if today.month > 1 else today.year - 1
        return _month_range_dates(prev_year, prev_month, prev_month)
    if re.search(r"(?:هذه\s+السنه|السنه\s+الحاليه|السنه\s+هذي|هذي\s+السنه)", norm_text):
        return {"date_from": date(today.year, 1, 1).isoformat(), "date_to": date(today.year, 12, 31).isoformat()}

    # 1) Numeric month range: "من شهر 1 إلى 3" / "من شهر خمسه لشهر 12" / "بين شهرين 5 و 12" / "من 5 لـ 12"
    range_match = re.search(
        r"(?:من\s+(?:شهر\s+)?(\d{1,2})\s+(?:إلى|الى|الي|حتى|لغاية|لعند|لين|الين|لشهر|لـ?)\s*(?:شهر\s+)?(\d{1,2})"
        r"|بين\s+(?:شهري|شهرين|شهر)\s+(\d{1,2})\s+(?:و\s*|(?:إلى|الى|الي|حتى|لشهر|لـ?)\s*)(?:شهر\s+)?(\d{1,2}))",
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
        if len(months_ordered) >= 2 and re.search(r"(?:من\s+.*?(?:الى|الي|حتى|لغاية))", norm_text):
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
