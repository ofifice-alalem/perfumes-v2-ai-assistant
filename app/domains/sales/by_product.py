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
        f"ملخص مبيعات المنتج «{product_name}»{period}:",
        f"• إجمالي مبيعات الصنف: {format_amount(summary['product_total'])}",
        f"• ورد في: {count:,} فاتورة",
        f"• إجمالي هذه الفواتير: {format_amount(summary['total_sales'])}",
    ]

    if summary["total_due"] > 0:
        lines.append(f"• المتبقي الآجل: {format_amount(summary['total_due'])}")

    return "\n".join(lines)


TOOL = ToolDefinition(
    name="get_product_sales_report",
    domain="sales",
    schema={
        "type": "function",
        "function": {
            "name": "get_product_sales_report",
            "description": "Sales for a specific product.",
            "parameters": {
                "type": "object",
                "properties": {
                    "m1": {"type": "integer", "description": "Start month 1-12"},
                    "m2": {"type": "integer", "description": "End month 1-12"},
                    "y": {"type": "integer", "description": "Year e.g. 2026"},
                    "product": {"type": "string", "description": "Product name"},
                },
                "required": ["product"],
                "additionalProperties": False,
            },
        },
    },
    allowed_params=frozenset({"date_from", "date_to", "product_name", "m1", "m2", "y", "product"}),
    handler=_run,
    formatter=_format,
    keywords=("المنتجات", "منتجات", "المنتج", "منتج"),
    priority=20,
)
