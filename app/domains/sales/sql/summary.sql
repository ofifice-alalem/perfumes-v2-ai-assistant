
/*
 * Sales Report
 * Database: perfumes_v2
 *
 * Parameters:
 * 1. date_from
 * 2. date_to
 * 3. salesperson_name
 * 4. customer_name
 * 5. payment_method_name
 * 6. category_name
 * 7. product_names
 */

WITH RECURSIVE
params AS (
    SELECT
        NULLIF(%s, '') AS date_from,
        NULLIF(%s, '') AS date_to,
        NULLIF(%s, '') AS salesperson_name,
        NULLIF(%s, '') AS customer_name,
        NULLIF(%s, '') AS payment_method_name,
        NULLIF(%s, '') AS category_name,
        NULLIF(%s, '') AS product_names
),

search_terms AS (
    SELECT
        TRIM(SUBSTRING_INDEX(product_names, ',', 1)) AS term,
        CASE
            WHEN LOCATE(',', product_names) > 0
            THEN SUBSTRING(product_names, LOCATE(',', product_names) + 1)
            ELSE ''
        END AS remaining
    FROM params
    WHERE product_names IS NOT NULL

    UNION ALL

    SELECT
        TRIM(SUBSTRING_INDEX(remaining, ',', 1)),
        CASE
            WHEN LOCATE(',', remaining) > 0
            THEN SUBSTRING(remaining, LOCATE(',', remaining) + 1)
            ELSE ''
        END
    FROM search_terms
    WHERE remaining <> ''
)

SELECT
    COALESCE(
        SUM(
            CASE
                WHEN p.payment_method_name IS NOT NULL THEN (
                    SELECT COALESCE(SUM(pm2.amount), 0)
                    FROM payments pm2
                    INNER JOIN payment_methods pmt2
                        ON pmt2.id = pm2.payment_method_id
                    WHERE pm2.invoice_id = i.id
                      AND pm2.deleted_at IS NULL
                      AND pmt2.name = p.payment_method_name
                )
                ELSE i.total
            END
        ),
        0
    ) AS total_sales,
    COUNT(*) AS invoices_count,
    COALESCE(
        SUM(
            CASE
                WHEN p.payment_method_name IS NOT NULL THEN (
                    SELECT COALESCE(SUM(pm2.amount), 0)
                    FROM payments pm2
                    INNER JOIN payment_methods pmt2
                        ON pmt2.id = pm2.payment_method_id
                    WHERE pm2.invoice_id = i.id
                      AND pm2.deleted_at IS NULL
                      AND pmt2.name = p.payment_method_name
                )
                ELSE i.paid_amount
            END
        ),
        0
    ) AS total_paid,
    COALESCE(
        SUM(
            CASE
                WHEN p.payment_method_name IS NOT NULL THEN 0
                ELSE i.due_amount
            END
        ),
        0
    ) AS total_due,
    ROUND(
        COALESCE(
            SUM(
                CASE
                    WHEN p.payment_method_name IS NOT NULL THEN (
                        SELECT COALESCE(SUM(pm2.amount), 0)
                        FROM payments pm2
                        INNER JOIN payment_methods pmt2
                            ON pmt2.id = pm2.payment_method_id
                        WHERE pm2.invoice_id = i.id
                          AND pm2.deleted_at IS NULL
                          AND pmt2.name = p.payment_method_name
                    )
                    ELSE i.total
                END
            ),
            0
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS average_invoice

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

    AND (
        p.customer_name IS NULL
        OR EXISTS (
            SELECT 1
            FROM customers c
            WHERE c.id = i.customer_id
              AND c.name = p.customer_name
        )
    )

    AND (
        p.payment_method_name IS NULL
        OR EXISTS (
            SELECT 1
            FROM payments pm
            INNER JOIN payment_methods pmt
                ON pmt.id = pm.payment_method_id
            WHERE pm.invoice_id = i.id
              AND pm.deleted_at IS NULL
              AND pmt.name = p.payment_method_name
        )
    )

    AND (
        p.category_name IS NULL
        OR EXISTS (
            SELECT 1
            FROM invoice_items ci
            INNER JOIN products cp
                ON cp.id = ci.product_id
            INNER JOIN categories cc
                ON cc.id = cp.category_id
            WHERE ci.invoice_id = i.id
              AND cc.name = p.category_name
        )
    )

    AND (
        p.product_names IS NULL
        OR EXISTS (
            SELECT 1
            FROM invoice_items fi
            INNER JOIN products fp
                ON fp.id = fi.product_id
            WHERE fi.invoice_id = i.id
              AND EXISTS (
                  SELECT 1
                  FROM search_terms st
                  WHERE st.term <> ''
                    AND fp.name LIKE CONCAT('%%', st.term, '%%')
              )
        )
    );
