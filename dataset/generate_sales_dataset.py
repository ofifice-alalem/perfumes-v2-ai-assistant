"""Generate a clean, contract-aligned LoRA fine-tuning dataset for Perfumes_v2 sales tools.

Output: dataset/sales_lora.jsonl
Format: ChatML-ready messages (system / user / assistant JSON tool call)
matching the exact live contract in app/domains/sales/*.py.
"""

import json
import random
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SYSTEM_PROMPT = (ROOT / "prompts" / "system.txt").read_text(encoding="utf-8").strip()
OUT_FILE = Path(__file__).resolve().parent / "sales_lora.jsonl"

# Real roles aligned with Perfumes_v2 (never mix seller & customer!)
SELLERS = ["سليم", "عبدو عمران", "خالد", "علي", "عمر", "طارق"]
CUSTOMERS = ["منصور", "أحمد", "محمد", "فاطمة", "يوسف", "شركة النور"]
PRODUCTS = [
    "اريابورا",
    "اريا بورا",
    "لاكوست وايت",
    "لكوست وايت",
    "عود ملكي",
    "مسك أبيض",
    "سفاري فرينش افينيو",
    "لانكوم",
    "ستلر تايم",
]
CATEGORIES = ["العطور الرجالية", "العطور النسائية", "الزيوت العطرية", "البخور"]

SINGLE_PAYMENTS = [
    ("نقدي", "نقدي"),
    ("النقدي", "نقدي"),
    ("نقداً", "نقدي"),
    ("كاش", "نقدي"),
    ("بطاقة", "بطاقة"),
    ("بطاقه", "بطاقة"),
    ("البطاقة", "بطاقة"),
    ("تحويل بنكي", "تحويل بنكي"),
    ("التحويل البنكي", "تحويل بنكي"),
    ("تحويل", "تحويل بنكي"),
]

# Diverse month expressions (digits, Arabic words, Libyan ranges, explicit years)
PERIODS: list[tuple[str, dict]] = [
    ("لشهر 1", {"m1": 1, "m2": 1}),
    ("في شهر 2", {"m1": 2, "m2": 2}),
    ("لشهر 3 سنة 2026", {"m1": 3, "m2": 3, "y": 2026}),
    ("في شهر 5", {"m1": 5, "m2": 5}),
    ("لشهر 6", {"m1": 6, "m2": 6}),
    ("في شهر 7 سنة 2026", {"m1": 7, "m2": 7, "y": 2026}),
    ("لشهر 8", {"m1": 8, "m2": 8}),
    ("في شهر 10", {"m1": 10, "m2": 10}),
    ("في شهر 12 سنة 2025", {"m1": 12, "m2": 12, "y": 2025}),
    ("في فبراير 2026", {"m1": 2, "m2": 2, "y": 2026}),
    ("في يوليو 2026", {"m1": 7, "m2": 7, "y": 2026}),
    ("في أغسطس", {"m1": 8, "m2": 8}),
    ("في مايو", {"m1": 5, "m2": 5}),
    ("من شهر 1 إلى 3", {"m1": 1, "m2": 3}),
    ("من شهر 5 إلى شهر 12", {"m1": 5, "m2": 12}),
    ("من شهر خمسه لشهر 12", {"m1": 5, "m2": 12}),
    ("من شهر خمسه الى شهر 10", {"m1": 5, "m2": 10}),
    ("بين شهرين 5 و 12", {"m1": 5, "m2": 12}),
    ("بين شهرين خمسه و 12", {"m1": 5, "m2": 12}),
    ("بين شهري 8 و 10", {"m1": 8, "m2": 10}),
    ("من 5 ل 12", {"m1": 5, "m2": 12}),
    ("من شهر 6 لين شهر 11 سنة 2026", {"m1": 6, "m2": 11, "y": 2026}),
    ("خلال سنة 2026", {"y": 2026}),
    ("في 2025", {"y": 2025}),
]


def make_row(example_id: str, user_query: str, tool_name: str, arguments: dict) -> dict:
    # Ensure strict canonical key order and drop any None values.
    clean_args = {k: v for k, v in arguments.items() if v is not None and v != ""}
    assistant_json = json.dumps(
        {"name": tool_name, "arguments": clean_args},
        ensure_ascii=False,
    )
    return {
        "id": example_id,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_query.strip()},
            {"role": "assistant", "content": assistant_json},
        ],
    }


def build_dataset() -> list[dict]:
    rng = random.Random(42)
    rows: list[dict] = []
    idx = 1

    def add(query: str, tool: str, args: dict) -> None:
        nonlocal idx
        rows.append(make_row(f"sales_{idx:04d}", query, tool, args))
        idx += 1

    # 1) General sales summaries (period only) — ~55 examples
    general_templates = [
        "كم إجمالي المبيعات {p}؟",
        "أعطني ملخص المبيعات {p}",
        "مبيعات {p}",
        "قداش بعنا {p}؟",
        "شن قيمة مبيعاتنا {p}؟",
        "نبي نعرف إجمالي البيع {p}",
    ]
    for p_text, p_args in PERIODS:
        tpl = rng.choice(general_templates)
        add(tpl.format(p=p_text), "get_sales_report", p_args)
        tpl2 = rng.choice(general_templates)
        if tpl2 != tpl:
            add(tpl2.format(p=p_text), "get_sales_report", p_args)
    add("كم إجمالي المبيعات الكلي؟", "get_sales_report", {})
    add("أعطني ملخص المبيعات العام", "get_sales_report", {})

    # 2) Seller / cashier queries (never confuse with customer or product!) — ~60 examples
    seller_templates = [
        "مبيعات البائع {s}",
        "مبيعات الكاشير {s}",
        "ملخص البائع {s} {p}",
        "كم باع الكاشير {s} {p}؟",
        "قداش باع البائع {s} {p}؟",
        "مبيعات {p} للكاشير {s}",
        "نبي مبيعات البائع {s} {p}",
    ]
    for s in SELLERS:
        add(f"مبيعات البائع {s}", "get_sales_report", {"seller": s})
        add(f"مبيعات الكاشير {s}", "get_sales_report", {"seller": s})
        for _ in range(8):
            p_text, p_args = rng.choice(PERIODS)
            tpl = rng.choice(seller_templates[2:])
            add(tpl.format(s=s, p=p_text), "get_sales_report", {"seller": s, **p_args})
    # STT 'الـ' edge case we saw in real logs
    add("ما هي مبيعات البائع السليم لشهر 8", "get_sales_report", {"seller": "سليم", "m1": 8, "m2": 8})
    add("مبيعات الكاشير السليم من شهر 6 إلى 8", "get_sales_report", {"seller": "سليم", "m1": 6, "m2": 8})

    # 3) Customer queries (Libyan 'زبون' + MSA 'عميل') — ~48 examples
    cust_templates = [
        "مبيعات العميل {c}",
        "مبيعات الزبون {c} {p}",
        "قداش اشترى العميل {c} {p}؟",
        "أعطني تقرير مبيعات العميل {c} {p}",
        "كم مبيعات الزبون {c} {p}؟",
        "نبي مبيعات العميل {c} {p}",
    ]
    for c in CUSTOMERS:
        add(f"مبيعات العميل {c}", "get_sales_report", {"customer": c})
        for _ in range(7):
            p_text, p_args = rng.choice(PERIODS)
            tpl = rng.choice(cust_templates[1:])
            add(tpl.format(c=c, p=p_text), "get_sales_report", {"customer": c, **p_args})

    # 4) Single payment method filter -> get_sales_report (NOT by_payment_method!) — ~60 examples
    for _ in range(30):
        s = rng.choice(SELLERS)
        pay_text, pay_val = rng.choice(SINGLE_PAYMENTS)
        if rng.random() < 0.7:
            p_text, p_args = rng.choice(PERIODS)
            q = rng.choice(
                [
                    f"مبيعات البائع {s} لوسيلة الدفع {pay_text} {p_text}",
                    f"ملخص البائع {s} {p_text} بوسيلة دفع {pay_text}",
                    f"مبيعات الكاشير {s} {p_text} بواسطة وسيلة الدفع {pay_text}",
                    f"قداش باع {s} {pay_text} {p_text}؟",
                ]
            )
            add(q, "get_sales_report", {"seller": s, "payment": pay_val, **p_args})
        else:
            q = rng.choice(
                [
                    f"مبيعات البائع {s} بوسيلة دفع {pay_text}",
                    f"ملخص البائع {s} لوسيلة الدفع {pay_text}",
                ]
            )
            add(q, "get_sales_report", {"seller": s, "payment": pay_val})

    for _ in range(20):
        pay_text, pay_val = rng.choice(SINGLE_PAYMENTS)
        p_text, p_args = rng.choice(PERIODS)
        q = rng.choice(
            [
                f"كم إجمالي المبيعات {pay_text} {p_text}؟",
                f"مبيعات {pay_text} {p_text}",
                f"قداش بعنا بوسيلة دفع {pay_text} {p_text}؟",
            ]
        )
        add(q, "get_sales_report", {"payment": pay_val, **p_args})

    # 5) ALL payment methods breakdown & debts -> get_sales_by_payment_method — ~55 examples
    pay_break_templates = [
        "تفصيل المبيعات حسب وسيلة الدفع {p}",
        "تفاصيل وسائل الدفع {p}",
        "أعطني المبيعات حسب طرق الدفع {p}",
        "نبي تفصيل المبيعات نقدي وبطاقة وتحويل {p}",
        "ما هي الديون والآجل {p}؟",
        "قداش الديون {p}؟",
        "المبالغ الآجلة {p}",
    ]
    for p_text, p_args in PERIODS:
        add(rng.choice(pay_break_templates[:4]).format(p=p_text), "get_sales_by_payment_method", p_args)
        add(rng.choice(pay_break_templates[4:]).format(p=p_text), "get_sales_by_payment_method", p_args)
    for s in SELLERS:
        add(f"تفصيلات وسائل الدفع للبائع {s}", "get_sales_by_payment_method", {"seller": s})
        p_text, p_args = rng.choice(PERIODS)
        add(
            f"تفصيل مبيعات الكاشير {s} حسب وسيلة الدفع {p_text}",
            "get_sales_by_payment_method",
            {"seller": s, **p_args},
        )
    add("تفصيل المبيعات حسب وسيلة الدفع", "get_sales_by_payment_method", {})
    add("ما هي الديون والمبالغ الآجلة؟", "get_sales_by_payment_method", {})

    # 6) Product sales -> get_product_sales_report — ~70 examples
    prod_templates = [
        "مبيعات المنتج {pr}",
        "مبيعات المنتجات {pr} {p}",
        "أريد مبيعات المنتج {pr} {p}",
        "المبيعات {p} للمنتج {pr}",
        "قداش بعنا من منتج {pr} {p}؟",
        "تقرير مبيعات المنتج {pr} {p}",
        "نبي مبيعات الصنف {pr} {p}",
    ]
    for pr in PRODUCTS:
        add(f"مبيعات المنتج {pr}", "get_product_sales_report", {"product": pr})
        for _ in range(6):
            p_text, p_args = rng.choice(PERIODS)
            tpl = rng.choice(prod_templates[1:])
            add(tpl.format(pr=pr, p=p_text), "get_product_sales_report", {"product": pr, **p_args})

    # 7) Category filter -> get_sales_report — ~20 examples
    for cat in CATEGORIES:
        add(f"مبيعات فئة {cat}", "get_sales_report", {"category": cat})
        for _ in range(4):
            p_text, p_args = rng.choice(PERIODS)
            add(
                f"كم مبيعات فئة {cat} {p_text}؟",
                "get_sales_report",
                {"category": cat, **p_args},
            )

    # Deduplicate by exact user query (keeping first)
    seen = set()
    unique_rows = []
    for row in rows:
        q = row["messages"][1]["content"]
        if q not in seen:
            seen.add(q)
            unique_rows.append(row)

    rng.shuffle(unique_rows)
    return unique_rows


def main() -> None:
    rows = build_dataset()
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUT_FILE.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    # Print breakdown by tool
    counts: dict[str, int] = {}
    for row in rows:
        tool_name = json.loads(row["messages"][2]["content"])["name"]
        counts[tool_name] = counts.get(tool_name, 0) + 1

    print(f"Generated {len(rows)} unique examples -> {OUT_FILE}")
    for name, count in sorted(counts.items()):
        print(f"  - {name}: {count}")


if __name__ == "__main__":
    main()
