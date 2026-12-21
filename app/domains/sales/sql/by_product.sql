WITH
matched_invoices AS (
    SELECT
        i.id,
        i.total,
        i.paid_amount,
        i.due_amount
    FROM invoices i
    WHERE i.deleted_at IS NULL
      AND (%s IS NULL OR i.created_at >= %s)
      AND (%s IS NULL OR i.created_at < DATE_ADD(%s, INTERVAL 1 DAY))
      AND EXISTS (
          SELECT 1
          FROM invoice_items ii
          WHERE ii.invoice_id = i.id
            AND ii.product_id = %s
      )
),

invoice_summary AS (
    SELECT
        COUNT(*) AS invoices_count,
        COALESCE(SUM(total), 0) AS total_sales,
        COALESCE(SUM(paid_amount), 0) AS total_paid,
        COALESCE(SUM(due_amount), 0) AS total_due,
        COALESCE(AVG(total), 0) AS average_invoice
    FROM matched_invoices
),

product_summary AS (
    SELECT
        COALESCE(SUM(ii.line_total), 0) AS product_total
    FROM invoice_items ii
    JOIN matched_invoices mi ON mi.id = ii.invoice_id
    WHERE ii.product_id = %s
),

payment_summary AS (
    SELECT
        pm.id AS payment_method_id,
        pm.name AS payment_method,
        COUNT(p.id) AS operations_count,
        SUM(p.amount) AS payment_total
    FROM payments p
    JOIN matched_invoices mi ON mi.id = p.invoice_id
    JOIN payment_methods pm ON pm.id = p.payment_method_id
    WHERE p.deleted_at IS NULL
    GROUP BY pm.id, pm.name
),

payment_totals AS (
    SELECT
        COALESCE(SUM(payment_total), 0) AS distributed_total,
        COUNT(*) AS payment_methods_count
    FROM payment_summary
)

SELECT
    'summary' AS result_type,
    NULL AS payment_method,
    NULL AS operations_count,
    NULL AS payment_total,
    s.invoices_count,
    s.total_sales,
    s.total_paid,
    s.total_due,
    s.average_invoice,
    ps.product_total,
    pt.distributed_total,
    pt.payment_methods_count,
    CASE
        WHEN s.total_sales > 0
        THEN ROUND(s.total_paid / s.total_sales * 100, 2)
        ELSE 0
    END AS collection_percentage,
    NULL AS payment_percentage
FROM invoice_summary s
CROSS JOIN product_summary ps
CROSS JOIN payment_totals pt

UNION ALL

SELECT
    'payment',
    p.payment_method,
    p.operations_count,
    p.payment_total,
    NULL,
    NULL,
    NULL,
    NULL,
    NULL,
    NULL,
    NULL,
    NULL,
    NULL,
    CASE
        WHEN pt.distributed_total > 0
        THEN ROUND(
            p.payment_total / pt.distributed_total * 100,
            2
        )
        ELSE 0
    END
FROM payment_summary p
CROSS JOIN payment_totals pt

ORDER BY result_type, payment_method;