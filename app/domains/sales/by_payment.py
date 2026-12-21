from pathlib import Path

from app.core.base import ToolDefinition
from app.core.formatting import (
    format_amount,
    get_report_period,
    get_report_subject,
    serialize_rows,
)
from app.database import execute_query
from app.domains.sales.matching import resolve_salesperson_name


SQL_FILE = Path(__file__).resolve().parent / "sql" / "by_payment.sql"


def _run(arguments: dict, user_message: str) -> list[dict]:
    if arguments.get("salesperson_name"):
        arguments["salesperson_name"] = resolve_salesperson_name(arguments["salesperson_name"])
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
    heading = (
        f"إليك تفصيل المبيعات حسب وسيلة الدفع{period}:"
        if subject == "المبيعات"
        else f"إليك تفصيل مبيعات {subject} حسب وسيلة الدفع{period}:"
    )

    lines = [heading, ""]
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
            "description": "Breakdown of ALL payment methods, or debts/unpaid credit (ديون/آجل).",
            "parameters": {
                "type": "object",
                "properties": {
                    "m1": {"type": "integer", "description": "Start month 1-12"},
                    "m2": {"type": "integer", "description": "End month 1-12"},
                    "y": {"type": "integer", "description": "Year e.g. 2026"},
                    "seller": {"type": "string", "description": "Salesperson"},
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    allowed_params=frozenset({"date_from", "date_to", "salesperson_name", "m1", "m2", "y", "seller"}),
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
