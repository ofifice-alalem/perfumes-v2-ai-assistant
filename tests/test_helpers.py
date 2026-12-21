import unittest

from app.core.arabic import (
    extract_date_range,
    extract_explicit_year,
    normalize_arabic_numbers,
    normalize_name,
)
from app.core.registry import discover_tools, get_tool
from app.domains.sales.matching import extract_product_name
from app.router import (
    is_greeting,
    remove_unrequested_filters,
    select_tool,
    validate_arguments,
)


class TestCoreAndSalesDomain(unittest.TestCase):
    def test_auto_discovery_registers_sales_tools(self):
        tools = discover_tools(force_reload=True)
        self.assertIn("get_sales_report", tools)
        self.assertIn("get_sales_by_payment_method", tools)
        self.assertIn("get_product_sales_report", tools)

    def test_normalize_arabic_numbers(self):
        self.assertEqual(
            normalize_arabic_numbers("من شهر ١ إلى ٣ سنة ٢٠٢٥"),
            "من شهر 1 إلى 3 سنة 2025",
        )

    def test_normalize_name_unifies_hamza_and_diacritics(self):
        self.assertEqual(normalize_name("أَحْمَد"), normalize_name("احمد"))
        self.assertEqual(normalize_name("منى"), normalize_name("مني"))

    def test_extract_single_month_deterministically(self):
        dates = extract_date_range("تفصيل المبيعات لشهر 2 سنة 2025")
        self.assertEqual(dates, {"date_from": "2025-02-01", "date_to": "2025-02-28"})

    def test_extract_arabic_month_name(self):
        dates = extract_date_range("مبيعات فبراير 2025")
        self.assertEqual(dates, {"date_from": "2025-02-01", "date_to": "2025-02-28"})

    def test_extract_month_range(self):
        dates = extract_date_range("المبيعات من شهر 1 إلى 3", latest_year_fn=lambda: 2025)
        self.assertEqual(dates, {"date_from": "2025-01-01", "date_to": "2025-03-31"})
        between = extract_date_range("مبيعات المنتج اريابورا بين شهري 8 و 10", latest_year_fn=lambda: 2026)
        self.assertEqual(between, {"date_from": "2026-08-01", "date_to": "2026-10-31"})
        spoken_from_to = extract_date_range(
            "مبيعات العميل منصور من شهر خمسه الى شهر 11",
            latest_year_fn=lambda: 2026,
        )
        self.assertEqual(spoken_from_to, {"date_from": "2026-05-01", "date_to": "2026-11-30"})
        spoken_between = extract_date_range(
            "مبيعات العميل منصور بين شهرين خمسه و11",
            latest_year_fn=lambda: 2026,
        )
        self.assertEqual(spoken_between, {"date_from": "2026-05-01", "date_to": "2026-11-30"})
        for phrase in (
            "اريد مبيعات العميل منصور من شهر خمسه لشهر 12",
            "مبيعات العميل منصور بين شهرين 5 و 12",
            "مبيعات العميل منصور من 5 ل 12",
            "مبيعات العميل منصور من شهر 5 لين شهر 12",
            "مبيعات العميل منصور من شهر 5 الى 12",
        ):
            self.assertEqual(
                extract_date_range(phrase, latest_year_fn=lambda: 2026),
                {"date_from": "2026-05-01", "date_to": "2026-12-31"},
                msg=phrase,
            )

    def test_remove_unrequested_filters_handles_hamza_difference(self):
        args = {"salesperson_name": "احمد", "customer_name": "خالد غير مذكور"}
        cleaned = remove_unrequested_filters(args, "مبيعات البائع أحمد في شهر يناير")
        self.assertEqual(cleaned, {"salesperson_name": "احمد"})

    def test_select_tool_routes_correctly(self):
        self.assertEqual(select_tool("إجمالي المبيعات لشهر يناير").name, "get_sales_report")
        self.assertEqual(
            select_tool("تفصيل المبيعات حسب وسيلة الدفع").name,
            "get_sales_by_payment_method",
        )
        self.assertEqual(
            select_tool("مبيعات المنتج عود ملكي").name,
            "get_product_sales_report",
        )

    def test_extract_product_name(self):
        self.assertEqual(extract_product_name("مبيعات المنتج مسك أبيض لشهر 5"), "مسك أبيض")
        self.assertEqual(extract_product_name("مبيعات المنتج اريابورا بين شهري 8 و 10"), "اريابورا")
        self.assertEqual(extract_product_name("مبيعات المنتج اريابورا خلال شهر 8"), "اريابورا")
        self.assertEqual(extract_product_name("اريد مبيعات المنتجات اريا بورا بين شهرين 8 و 12"), "اريا بورا")

    def test_extract_explicit_year(self):
        self.assertEqual(extract_explicit_year("مبيعات سنة ٢٠٢٤"), 2024)
        self.assertIsNone(extract_explicit_year("مبيعات شهر 5"))

    def test_validate_arguments_drops_bad_date(self):
        tool = get_tool("get_sales_report")
        cleaned = validate_arguments({"date_from": "2025-13-40", "salesperson_name": "سليم"}, tool)
        self.assertEqual(cleaned, {"salesperson_name": "سليم"})

    def test_greeting_detection(self):
        self.assertTrue(is_greeting("مرحبا"))
        self.assertTrue(is_greeting("السلام عليكم!"))
        self.assertTrue(is_greeting("Hello"))
        self.assertFalse(is_greeting("كم إجمالي المبيعات في شهر 2"))


if __name__ == "__main__":
    unittest.main()
