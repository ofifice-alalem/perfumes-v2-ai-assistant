from pathlib import Path

from app.core.base import ToolDefinition
from app.core.formatting import format_amount, get_report_period, serialize_rows
from app.database import execute_query
from app.domains.sales.matching import resolve_product_id


SQL_FILE = Path(__file__).resolve().parent / "sql" / "by_product.sql"


def _run(arguments: dict, user_message: str) -> list[dict]:
    resolve_product_id(arguments, user_message)
    date_from = arguments.get("date_from")
    date_to = arguments.get("date_to")
    product_id = arguments["product_id"]
    params = (date_from, date_from, date_to, date_to, product_id, product_id)
    rows = execute_query(SQL_FILE.read_text(encoding="utf-8"), params)
    return serialize_rows(rows)


def _format(rows: list[dict], filters: dict) -> str:
    summary = next((row for row in rows if row["result_type"] == "summary"), None)
    if not summary:
        return "لم يتم العثور على بيانات التقرير."

    count = summary["invoices_count"]
    if count == 0:
        return "لم يتم العثور على فواتير تحتوي على هذا المنتج خلال الفترة المحددة."

    product_name = filters["product_name"]
    period = get_report_period(filters)

    lines = [
        f"تقرير مبيعات المنتج {product_name}{period}:",
        "",
        f"إجمالي مبيعات الفواتير: {format_amount(summary['total_sales'])}",
        f"عدد الفواتير: {count:,}",
        f"إجمالي المدفوع: {format_amount(summary['total_paid'])}",
        f"المتبقي الآجل: {format_amount(summary['total_due'])}",
        f"متوسط الفاتورة: {format_amount(summary['average_invoice'])}",
        f"نسبة التحصيل: {summary['collection_percentage']}%",
        "",
        f"إجمالي الصنف (نتائج البحث): {format_amount(summary['product_total'])}",
        "",
        "تفصيل وسائل الدفع والتحصيل:",
    ]

    payment_rows = [row for row in rows if row["result_type"] == "payment"]
    if payment_rows:
        for row in payment_rows:
            lines.append(
                f"{row['payment_method']} ({row['operations_count']} عملية): "
                f"{format_amount(row['payment_total'])} ({row['payment_percentage']}%)"
            )
    else:
        lines.append("لا توجد مدفوعات مسجلة لهذه الفواتير.")

    lines.extend(["", f"إجمالي المدفوعات الموزعة: {format_amount(summary['distributed_total'])}"])
    if summary["total_due"] > 0:
        lines.append(f"المتبقي الآجل: {format_amount(summary['total_due'])}")

    return "\n".join(lines)


TOOL = ToolDefinition(
    name="get_product_sales_report",
    domain="sales",
    schema={
        "type": "function",
        "function": {
            "name": "get_product_sales_report",
            "description": (
                "Use whenever the user asks about sales of a specific product, "
                "including payment method breakdown. Do not use the general payment "
                "report for product-specific requests. Never generate SQL or IDs."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date_from": {"type": "string", "description": "Start date (YYYY-MM-DD)."},
                    "date_to": {"type": "string", "description": "End date (YYYY-MM-DD)."},
                    "product_name": {
                        "type": "string",
                        "description": "Product name exactly as mentioned by the user.",
                    },
                },
                "required": ["product_name"],
                "additionalProperties": False,
            },
        },
    },
    allowed_params=frozenset({"date_from", "date_to", "product_name"}),
    handler=_run,
    formatter=_format,
    keywords=("المنتج", "منتج"),
    priority=20,
)
