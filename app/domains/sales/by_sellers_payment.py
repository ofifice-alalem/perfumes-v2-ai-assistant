from pathlib import Path

from app.core.base import ToolDefinition
from app.core.formatting import format_amount, get_report_period, serialize_rows
from app.database import execute_query


SQL_FILE = Path(__file__).resolve().parent / "sql" / "by_sellers_payment.sql"


def _run(arguments: dict, user_message: str) -> list[dict]:
    params = (arguments.get("date_from"), arguments.get("date_to"))
    rows = serialize_rows(execute_query(SQL_FILE.read_text(encoding="utf-8"), params))
    if not rows:
        return []

    grouped: dict[str, dict] = {}
    for row in rows:
        seller = row["seller_name"]
        amount = float(row["amount"] or 0)
        entry = grouped.setdefault(
            seller,
            {
                "seller": seller,
                "invoices_count": int(row["invoices_count"] or 0),
                "total": 0.0,
                "methods": [],
            },
        )
        entry["total"] += amount
        entry["methods"].append(
            {
                "payment_method": row["payment_method"],
                "amount": amount,
            }
        )

    sellers = sorted(grouped.values(), key=lambda item: item["total"], reverse=True)
    return sellers


def _format(sellers: list[dict], filters: dict) -> str:
    if not sellers:
        return "لم يتم العثور على مبيعات للبائعين خلال الفترة المحددة."

    period = get_report_period(filters)
    lines = [f"تفصيل مبيعات البائعين حسب وسيلة الدفع{period}:", ""]
    grand_total = 0.0

    for entry in sellers:
        grand_total += entry["total"]
        lines.append(
            f"• {entry['seller']} ({entry['invoices_count']} فاتورة) — "
            f"الإجمالي: {format_amount(entry['total'])}"
        )
        for m in entry["methods"]:
            if m["amount"] > 0:
                lines.append(f"   - {m['payment_method']}: {format_amount(m['amount'])}")
        lines.append("")

    lines.append(f"الإجمالي الكلي لكل البائعين: {format_amount(grand_total)}")
    return "\n".join(lines)


TOOL = ToolDefinition(
    name="get_sellers_payment_breakdown",
    domain="sales",
    schema={
        "type": "function",
        "function": {
            "name": "get_sellers_payment_breakdown",
            "description": "Breakdown of sales by payment method for ALL sellers/cashiers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "m1": {"type": "integer", "description": "Start month 1-12"},
                    "m2": {"type": "integer", "description": "End month 1-12"},
                    "y": {"type": "integer", "description": "Year e.g. 2026"},
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    allowed_params=frozenset({"date_from", "date_to", "m1", "m2", "y"}),
    handler=_run,
    formatter=_format,
    keywords=(
        "للبائعين",
        "البائعين",
        "كل البائعين",
        "جميع البائعين",
        "لكل بائع",
        "للكاشيرات",
        "الكاشيرات",
        "لكل كاشير",
        "بين البائعين",
        "البيع للبائعين",
        "مبيعات البائعين",
    ),
    priority=25,
)
