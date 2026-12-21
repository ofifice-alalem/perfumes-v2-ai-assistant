from decimal import Decimal


def serialize_row(row: dict) -> dict:
    return {
        key: float(value) if isinstance(value, Decimal) else value
        for key, value in row.items()
    }


def serialize_rows(rows: list[dict]) -> list[dict]:
    return [serialize_row(row) for row in rows]


def format_amount(value) -> str:
    if value is None:
        value = 0
    formatted = f"{float(value):,.2f}".rstrip("0").rstrip(".")
    return f"{formatted} دينار"


def get_report_subject(filters: dict) -> str:
    if filters.get("customer_name"):
        return f"العميل {filters['customer_name']}"
    if filters.get("salesperson_name"):
        return f"البائع {filters['salesperson_name']}"
    if filters.get("product_names"):
        return f"المنتج {filters['product_names']}"
    if filters.get("product_name"):
        return f"المنتج {filters['product_name']}"
    if filters.get("category_name"):
        return f"فئة {filters['category_name']}"
    return "المبيعات"


def get_report_period(filters: dict) -> str:
    if filters.get("date_from") and filters.get("date_to"):
        return f" خلال الفترة من {filters['date_from']} إلى {filters['date_to']}"
    return " (كل الفترات - بدون فلتر تاريخ)"
