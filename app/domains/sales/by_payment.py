from pathlib import Path

from app.core.base import ToolDefinition
from app.core.formatting import (
    format_amount,
    get_report_period,
    get_report_subject,
    serialize_rows,
)
from app.database import execute_query


SQL_FILE = Path(__file__).resolve().parent / "sql" / "by_payment.sql"


def _run(arguments: dict, user_message: str) -> list[dict]:
    params = (
        arguments.get("date_from"),
        arguments.get("date_to"),
        arguments.get("salesperson_name"),
    )
    rows = execute_query(SQL_FILE.read_text(encoding="utf-8"), params)
    return serialize_rows(rows)


def _format(rows: list[dict], filters: dict) -> str:
    if not rows:
        return "لم يتم العثور على بيانات مطابقة لمعايير البحث."

    subject = get_report_subject(filters)
    period = get_report_period(filters)

    lines = [f"إليك تفصيل مبيعات {subject} حسب وسيلة الدفع{period}:", ""]
    total = 0
    for row in rows:
        amount = row["amount"]
        total += amount
        lines.append(f"{row['payment_method']}: {format_amount(amount)}")

    lines.extend(["", f"الإجمالي الكلي: {format_amount(total)}"])
    return "\n".join(lines)


TOOL = ToolDefinition(
    name="get_sales_by_payment_method",
    domain="sales",
    schema={
        "type": "function",
        "function": {
            "name": "get_sales_by_payment_method",
            "description": (
                "Run the sales breakdown by payment method. Use when the user asks for "
                "sales details by payment method, cash, card, bank transfer, or debts, "
                "without requesting a specific product. Never generate SQL or use IDs."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date_from": {"type": "string", "description": "Start date (YYYY-MM-DD)."},
                    "date_to": {"type": "string", "description": "End date (YYYY-MM-DD)."},
                    "salesperson_name": {"type": "string", "description": "Exact salesperson name."},
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    allowed_params=frozenset({"date_from", "date_to", "salesperson_name"}),
    handler=_run,
    formatter=_format,
    keywords=(
        "تفصيل",
        "تفاصيل",
        "حسب وسيلة الدفع",
        "وسائل الدفع",
        "طريقة الدفع",
        "طرق الدفع",
        "وسيلة الدفع",
        "نقدي",
        "بطاقة",
        "تحويل بنكي",
        "تحويل مصرفي",
        "ديون",
        "آجل",
        "اجل",
    ),
    priority=10,
)
