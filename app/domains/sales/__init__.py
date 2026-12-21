"""Sales domain manifest: concise description of the domain and its tools."""

from app.core.base import DomainDefinition
from app.domains.sales.by_payment import TOOL as PAYMENT_TOOL
from app.domains.sales.by_product import TOOL as PRODUCT_TOOL
from app.domains.sales.by_sellers_payment import TOOL as SELLERS_PAYMENT_TOOL
from app.domains.sales.summary import TOOL as SUMMARY_TOOL


DOMAIN = DomainDefinition(
    name="sales",
    description="المبيعات والفواتير والمدفوعات والديون ومبيعات المنتجات",
    keywords=(
        "مبيعات",
        "بيع",
        "فاتورة",
        "فواتير",
        "دفع",
        "وسيلة الدفع",
        "نقدي",
        "بطاقة",
        "تحويل",
        "ديون",
        "آجل",
        "اجل",
        "المنتج",
        "منتج",
        "عميل",
        "بائع",
        "بائعين",
        "للبائعين",
    ),
    default_tool=SUMMARY_TOOL.name,
    priority=10,
    tools=(
        SELLERS_PAYMENT_TOOL,
        PRODUCT_TOOL,
        PAYMENT_TOOL,
        SUMMARY_TOOL,
    ),
)

TOOLS = DOMAIN.tools
