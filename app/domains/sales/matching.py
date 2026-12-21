import re
from difflib import SequenceMatcher

from app.core.arabic import normalize_name
from app.core.base import ClarificationNeeded
from app.database import execute_query


def get_latest_sales_year() -> int | None:
    rows = execute_query(
        """
        SELECT YEAR(MAX(created_at)) AS latest_year
        FROM invoices
        WHERE deleted_at IS NULL
        """
    )
    if not rows or rows[0]["latest_year"] is None:
        return None
    return int(rows[0]["latest_year"])


def extract_product_name(message: str) -> str | None:
    pattern = (
        r"(?:المنتجات|منتجات|المنتج|منتج)\s+(.+?)"
        r"(?=\s+(?:من|إلى|الى|حتى)\s+(?:شهر|تاريخ)"
        r"|\s+بين\s+(?:شهري|شهرين|شهر|تاريخ)"
        r"|\s+(?:لشهر|في\s+شهر|شهر|خلال|لسنة|في\s+سنة|سنة)\b"
        r"|[،,]|$)"
    )
    match = re.search(pattern, message, re.IGNORECASE)
    return match.group(1).strip() if match else None


def _compact_name(value: str) -> str:
    return normalize_name(value).replace(" ", "")


def match_product_name(user_name: str) -> dict:
    if not user_name:
        return {"status": "not_found"}

    rows = execute_query("SELECT name FROM products ORDER BY name")
    products = [row["name"] for row in rows]
    if not products:
        return {"status": "not_found"}

    query = normalize_name(user_name)
    query_compact = _compact_name(user_name)
    normalized_products = {normalize_name(name): name for name in products}
    compact_products = {_compact_name(name): name for name in products}

    if query in normalized_products:
        return {"status": "matched", "name": normalized_products[query], "score": 100}

    # Exact match ignoring spaces (e.g. "اريا بورا" == "اريابورا", "لاكوستوايت" == "لاكوست وايت").
    if query_compact in compact_products:
        return {"status": "matched", "name": compact_products[query_compact], "score": 100}

    partial_matches = [
        name for name in products
        if query in normalize_name(name) or query_compact in _compact_name(name)
    ]
    if len(partial_matches) == 1:
        return {"status": "matched", "name": partial_matches[0], "score": 100}

    scores = [
        (name, SequenceMatcher(None, query_compact, _compact_name(name)).ratio() * 100)
        for name in products
    ]
    scores.sort(key=lambda item: item[1], reverse=True)
    best_name, best_score = scores[0]

    if best_score >= 88:
        return {"status": "matched", "name": best_name, "score": round(best_score, 1)}
    if best_score >= 72:
        return {"status": "confirmation", "name": best_name, "score": round(best_score, 1)}

    return {
        "status": "not_found",
        "suggestions": [
            {"name": name, "score": round(score, 1)} for name, score in scores[:3]
        ],
    }


def _clarification_message(original_name: str, result: dict) -> str:
    if result["status"] == "confirmation":
        return (
            f"هل تقصد المنتج «{result['name']}»؟ "
            f"نسبة التشابه {result['score']}%. "
            "يرجى تأكيد اسم المنتج."
        )
    suggestions = result.get("suggestions", [])
    if suggestions:
        names = "، ".join(item["name"] for item in suggestions)
        return (
            f"لم أتمكن من تحديد المنتج «{original_name}». "
            f"أقرب المنتجات: {names}. "
            "يرجى كتابة الاسم بشكل أوضح."
        )
    return f"لم يتم العثور على المنتج «{original_name}» في قاعدة البيانات."


def resolve_product_name(arguments: dict, user_message: str) -> dict:
    # Prefer the LLM-extracted product name; fall back to regex only if missing.
    original_name = arguments.get("product_names") or extract_product_name(user_message)
    if not original_name:
        return arguments

    result = match_product_name(original_name)
    if result["status"] == "matched":
        arguments["product_names"] = result["name"]
        return arguments
    raise ClarificationNeeded(
        _clarification_message(original_name, result),
        suggested_name=result.get("name") if result["status"] == "confirmation" else None,
    )


ROLE_PREFIXES = ("البائع ", "بائع ", "الكاشير ", "كاشير ", "العميل ", "عميل ", "الزبون ", "زبون ")


def resolve_salesperson_name(raw_name: str | None) -> str | None:
    """Match a spoken/typed salesperson name (including role prefix/'الـ') against DB users."""
    if not raw_name:
        return None
    cleaned = raw_name.strip(" '\"`,،.!?")
    norm_cleaned = normalize_name(cleaned)
    for prefix in ROLE_PREFIXES:
        if norm_cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
            break

    rows = execute_query("SELECT name FROM users ORDER BY name")
    users = [row["name"] for row in rows if row.get("name")]
    if not users:
        return cleaned

    def _strip_al(s: str) -> str:
        norm = normalize_name(s)
        return norm[2:] if norm.startswith("ال") and len(norm) > 3 else norm

    query = _strip_al(cleaned)
    by_norm = {normalize_name(u): u for u in users}
    by_stripped = {_strip_al(u): u for u in users}
    if normalize_name(cleaned) in by_norm:
        return by_norm[normalize_name(cleaned)]
    if query in by_stripped:
        return by_stripped[query]
    partial = [u for u in users if query and query in _strip_al(u)]
    if len(partial) == 1:
        return partial[0]
    return cleaned


def resolve_payment_method_name(raw_name: str | None) -> str | None:
    """Match a spoken/typed payment method (e.g. 'النقدي' -> 'نقدي') against DB payment_methods."""
    if not raw_name:
        return None
    rows = execute_query("SELECT name FROM payment_methods ORDER BY name")
    methods = [row["name"] for row in rows if row.get("name")]
    if not methods:
        return raw_name

    def _norm(s: str) -> str:
        return normalize_name(s).replace("ة", "ه")

    def _strip_al(s: str) -> str:
        words = _norm(s).split()
        return " ".join(w[2:] if w.startswith("ال") and len(w) > 3 else w for w in words)

    norm_raw = _norm(raw_name)
    stripped_raw = _strip_al(raw_name)
    for m in methods:
        if _norm(m) == norm_raw or _strip_al(m) == stripped_raw:
            return m
    for m in methods:
        if stripped_raw and (stripped_raw in _strip_al(m) or _strip_al(m) in stripped_raw):
            return m
    return raw_name


def resolve_product_id(arguments: dict, user_message: str) -> dict:
    # Prefer the LLM-extracted product name; fall back to regex only if missing.
    original_name = arguments.get("product_name") or extract_product_name(user_message)
    if not original_name:
        raise ClarificationNeeded("يرجى تحديد اسم المنتج.")

    result = match_product_name(original_name)
    if result["status"] != "matched":
        raise ClarificationNeeded(
            _clarification_message(original_name, result),
            suggested_name=result.get("name") if result["status"] == "confirmation" else None,
        )

    rows = execute_query(
        "SELECT id, name FROM products WHERE name = %s LIMIT 1",
        (result["name"],),
    )
    if not rows:
        raise ClarificationNeeded(f"لم يتم العثور على معرّف المنتج «{result['name']}».")

    arguments["product_id"] = int(rows[0]["id"])
    arguments["product_name"] = rows[0]["name"]
    return arguments
