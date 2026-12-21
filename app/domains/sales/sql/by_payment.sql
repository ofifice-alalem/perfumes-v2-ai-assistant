
/*
 * Sales by Payment Method Report
 * Database: perfumes_v2
 *
 * Parameters:
 * 1. date_from
 * 2. date_to
 * 3. salesperson_name
 */

WITH
params AS (
    SELECT
        NULLIF(%s, '') AS date_from,
        NULLIF(%s, '') AS date_to,
        NULLIF(%s, '') AS salesperson_name
),

filtered_invoices AS (
    SELECT
        i.id,
        i.total,
        i.due_amount
    FROM invoices i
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
      AND (
          p.salesperson_name IS NULL
          OR EXISTS (
              SELECT 1
              FROM users u
              WHERE u.id = i.user_id
                AND u.name = p.salesperson_name
          )
      )
),

payment_totals AS (
    SELECT
        pm.payment_method_id,
        SUM(pm.amount) AS amount
    FROM payments pm
    INNER JOIN filtered_invoices fi
        ON fi.id = pm.invoice_id
    WHERE pm.deleted_at IS NULL
    GROUP BY pm.payment_method_id
),

report_rows AS (
    SELECT
        pmt.name AS payment_method,
        COALESCE(pt.amount, 0) AS amount,
        pmt.id AS sort_order
    FROM payment_methods pmt
    LEFT JOIN payment_totals pt
        ON pt.payment_method_id = pmt.id

    UNION ALL

    SELECT
        'ديون (آجل)' AS payment_method,
        COALESCE(SUM(due_amount), 0) AS amount,
        999999 AS sort_order
    FROM filtered_invoices
)

SELECT
    payment_method,
    amount
FROM report_rows
ORDER BY sort_order;
