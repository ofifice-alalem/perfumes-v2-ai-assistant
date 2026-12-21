/*
 * Sellers Payment Method Breakdown Report
 * Database: perfumes_v2
 *
 * Parameters:
 * 1. date_from
 * 2. date_to
 */

WITH
params AS (
    SELECT
        NULLIF(%s, '') AS date_from,
        NULLIF(%s, '') AS date_to
),

filtered_invoices AS (
    SELECT
        i.id,
        i.user_id,
        u.name AS seller_name,
        i.total,
        i.due_amount
    FROM invoices i
    INNER JOIN users u
        ON u.id = i.user_id
    CROSS JOIN params p
    WHERE i.deleted_at IS NULL
      AND (
          p.date_from IS NULL
          OR i.created_at >= CONCAT(p.date_from, ' 00:00:00')
      )
      AND (
          p.date_to IS NULL
          OR i.created_at <= CONCAT(p.date_to, ' 23:59:59')
      )
),

active_sellers AS (
    SELECT
        user_id,
        seller_name,
        COUNT(*) AS invoices_count
    FROM filtered_invoices
    GROUP BY user_id, seller_name
),

payment_totals AS (
    SELECT
        fi.user_id,
        pm.payment_method_id,
        SUM(pm.amount) AS amount
    FROM payments pm
    INNER JOIN filtered_invoices fi
        ON fi.id = pm.invoice_id
    WHERE pm.deleted_at IS NULL
    GROUP BY fi.user_id, pm.payment_method_id
),

due_totals AS (
    SELECT
        user_id,
        COALESCE(SUM(due_amount), 0) AS amount
    FROM filtered_invoices
    GROUP BY user_id
),

report_rows AS (
    SELECT
        s.seller_name,
        s.invoices_count,
        pmt.name AS payment_method,
        COALESCE(pt.amount, 0) AS amount,
        pmt.id AS sort_order
    FROM active_sellers s
    CROSS JOIN payment_methods pmt
    LEFT JOIN payment_totals pt
        ON pt.user_id = s.user_id
       AND pt.payment_method_id = pmt.id

    UNION ALL

    SELECT
        s.seller_name,
        s.invoices_count,
        'ديون (آجل)' AS payment_method,
        COALESCE(dt.amount, 0) AS amount,
        999999 AS sort_order
    FROM active_sellers s
    LEFT JOIN due_totals dt
        ON dt.user_id = s.user_id
)

SELECT
    seller_name,
    invoices_count,
    payment_method,
    amount
FROM report_rows
ORDER BY seller_name, sort_order;
