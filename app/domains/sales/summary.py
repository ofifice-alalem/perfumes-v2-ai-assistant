from decimal import Decimal
from pathlib import Path

from app.core.base import ToolDefinition
from app.core.formatting import (
    format_amount,
    get_report_period,
    get_report_subject,
    serialize_row,
)
from app.database import execute_query
from app.domains.sales.matching import (
    resolve_payment_method_name,
    resolve_product_name,
    resolve_salesperson_name,
)


SQL_FILE = Path(__file__).resolve().parent / "sql" / "summary.sql"


def _run(arguments: dict, user_message: str) -> dict:
    resolve_product_name(arguments, user_message)
    if arguments.get("salesperson_name"):
        arguments["salesperson_name"] = resolve_salesperson_name(arguments["salesperson_name"])
    if arguments.get("payment_method_name"):
        arguments["payment_method_name"] = resolve_payment_method_name(arguments["payment_method_name"])
    params = (
        arguments.get("date_from"),
        arguments.get("date_to"),
        arguments.get("salesperson_name"),
        arguments.get("customer_name"),
        arguments.get("payment_method_name"),
        arguments.get("category_name"),
        arguments.get("product_names"),
    )
    rows = execute_query(SQL_FILE.read_text(encoding="utf-8"), params)
    if not rows:
        return serialize_row(
            {
                "total_sales": Decimal("0"),
                "invoices_count": 0,
                "total_paid": Decimal("0"),
                "total_due": Decimal("0"),
                "average_invoice": Decimal("0"),
            }
        )
    return serialize_row(rows[0])


def _payment_phrase(method: str | None) -> str:
    if not method:
        return ""
    m = method.strip()
    if m == "نقدي":
        return " للتحصيل النقدي"
    if m == "بطاقة":
        return " للتحصيل بالبطاقة"
    if m == "تحويل بنكي":
        return " للتحصيل بالتحويل البنكي"
    return f" لوسيلة الدفع {m}"


def _format(report: dict, filters: dict) -> str:
    count = report["invoices_count"]
    if count == 0:
        return "لم يتم العثور على فواتير مطابقة لمعايير البحث."

    total = report["total_sales"]
    paid = report["total_paid"]
    due = report["total_due"]
    average = report["average_invoice"]
    subject = get_report_subject(filters)
    period = get_report_period(filters)
    pay_phrase = _payment_phrase(filters.get("payment_method_name"))

    lines = [
        f"إليك ملخص {subject}{pay_phrase}{period}:",
        "",
        f"إجمالي المبيعات: {format_amount(total)}",
        f"عدد الفواتير: {count:,}",
        f"إجمالي المدفوع: {format_amount(paid)}",
        f"إجمالي المتبقي: {format_amount(due)}",
        f"متوسط الفاتورة: {format_amount(average)}",
        "",
    ]

    if due > 0:
        lines.append(f"يوجد مبلغ مستحق قدره {format_amount(due)} على {subject}.")
        if paid == 0:
            lines.append("لم يتم تسجيل أي مبلغ مدفوع في هذه الفواتير.")
        if filters.get("customer_name"):
            lines.append(f"هل تريد معرفة تفاصيل دين العميل {filters['customer_name']}؟")
        else:
            lines.append("هل تريد معرفة تفاصيل المبالغ المتبقية؟")
    else:
        lines.append("تم سداد كامل قيمة الفواتير، ولا يوجد مبلغ متبقٍ.")

    return "\n".join(lines)


TOOL = ToolDefinition(
    name="get_sales_report",
    domain="sales",
    schema={
        "type": "function",
        "function": {
            "name": "get_sales_report",
            "description": "Sales summary (totals, count, paid, due, avg). Use when filtering by one payment method, seller, customer, or category.",
            "parameters": {
                "type": "object",
                "properties": {
                    "m1": {"type": "integer", "description": "Start month 1-12"},
                    "m2": {"type": "integer", "description": "End month 1-12"},
                    "y": {"type": "integer", "description": "Year e.g. 2026"},
                    "seller": {"type": "string", "description": "Salesperson"},
                    "customer": {"type": "string", "description": "Customer"},
                    "payment": {"type": "string", "description": "Payment method"},
                    "category": {"type": "string", "description": "Category"},
                    "product": {"type": "string", "description": "Product name"},
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    allowed_params=frozenset(
        {
            "date_from",
            "date_to",
            "salesperson_name",
            "customer_name",
            "payment_method_name",
            "category_name",
            "product_names",
            "m1",
            "m2",
            "y",
            "seller",
            "customer",
            "payment",
            "category",
            "product",
        }
    ),
    handler=_run,
    formatter=_format,
    keywords=(),
    priority=0,
)
