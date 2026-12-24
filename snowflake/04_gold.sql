/*
04_gold.sql - business-ready tables and metrics used by the app.
Column names here must match services/finance_service.py.

Window 3 contract (brief D2, D2d, D3):
- Gold reads Silver rows WHERE is_valid only (Silver keeps invalid rows, flagged).
- Collections and revenue count payment_status = 'SUCCESS' only, by receipt month
  (payment_date). amount_paid on FAILED / REVERSED rows is the attempted amount.
- Revenue = successful interest_paid + late_fee_paid. Principal is never revenue.
- Amount due is reported by due month (due_date).
- Budget vs actual compares department + month, so unequal horizons are visible.
*/
USE SCHEMA METADATA_MIRROR.GOLD;

CREATE OR REPLACE VIEW DIM_CUSTOMER AS
SELECT customer_id, full_name, email, phone, pan_number, date_of_birth,
       city, state, customer_segment, credit_score, created_at
FROM METADATA_MIRROR.SILVER.CUSTOMERS
WHERE is_valid;

CREATE OR REPLACE VIEW FACT_LOAN AS
SELECT l.loan_id, l.customer_id, c.customer_segment, l.loan_type, l.principal_amount,
       l.interest_rate, l.tenure_months, l.start_date, l.status
FROM METADATA_MIRROR.SILVER.LOANS l
LEFT JOIN METADATA_MIRROR.SILVER.CUSTOMERS c ON c.customer_id = l.customer_id AND c.is_valid
WHERE l.is_valid;

CREATE OR REPLACE VIEW FACT_PAYMENT AS
SELECT p.payment_id, p.loan_id, l.loan_type, p.due_date, p.payment_date,
       p.amount_due, p.amount_paid, p.days_late, p.payment_method,
       p.payment_status, p.interest_paid, p.principal_paid, p.late_fee_paid,
       (p.days_late > 0)                                     AS is_late,
       (p.payment_status = 'SUCCESS')                        AS is_success,
       IFF(p.payment_status = 'SUCCESS', p.amount_paid, 0)   AS collected_amount,
       IFF(p.payment_status = 'SUCCESS', p.interest_paid + p.late_fee_paid, 0) AS revenue_amount
FROM METADATA_MIRROR.SILVER.PAYMENTS p
LEFT JOIN METADATA_MIRROR.SILVER.LOANS l ON l.loan_id = p.loan_id AND l.is_valid
WHERE p.is_valid;

CREATE OR REPLACE VIEW LOAN_PORTFOLIO_SUMMARY AS
SELECT loan_type, status, COUNT(*) AS loan_count, SUM(principal_amount) AS total_principal
FROM FACT_LOAN
GROUP BY loan_type, status;

CREATE OR REPLACE VIEW MONTHLY_COLLECTIONS COMMENT = 'Due by due month; collected (SUCCESS only) by receipt month' AS
WITH due AS (
  SELECT DATE_TRUNC('month', due_date) AS payment_month, SUM(amount_due) AS amount_due
  FROM FACT_PAYMENT GROUP BY 1
), collected AS (
  SELECT DATE_TRUNC('month', payment_date) AS payment_month,
         SUM(amount_paid)    AS amount_collected,
         SUM(principal_paid) AS principal_collected,
         SUM(interest_paid)  AS interest_collected,
         SUM(late_fee_paid)  AS late_fee_collected,
         COUNT(*)            AS successful_payments
  FROM FACT_PAYMENT WHERE is_success GROUP BY 1
)
SELECT COALESCE(d.payment_month, c.payment_month) AS payment_month,
       COALESCE(d.amount_due, 0)          AS amount_due,
       COALESCE(c.amount_collected, 0)    AS amount_collected,
       COALESCE(c.principal_collected, 0) AS principal_collected,
       COALESCE(c.interest_collected, 0)  AS interest_collected,
       COALESCE(c.late_fee_collected, 0)  AS late_fee_collected,
       COALESCE(c.successful_payments, 0) AS successful_payments
FROM due d FULL OUTER JOIN collected c ON c.payment_month = d.payment_month;

CREATE OR REPLACE VIEW MONTHLY_REVENUE COMMENT = 'Successful interest + late fees by receipt month; principal excluded' AS
SELECT DATE_TRUNC('month', payment_date) AS revenue_month,
       SUM(interest_paid)                AS interest_revenue,
       SUM(late_fee_paid)                AS late_fee_revenue,
       SUM(interest_paid + late_fee_paid) AS total_revenue,
       COUNT(*)                          AS successful_payments
FROM FACT_PAYMENT
WHERE is_success
GROUP BY revenue_month;

CREATE OR REPLACE VIEW BUDGET_VS_ACTUAL_MONTHLY COMMENT = 'Department + month; NULL side means no budget or no spend that month' AS
WITH budget AS (
  SELECT department, budget_month AS month, SUM(budget_amount) AS budget_amount
  FROM METADATA_MIRROR.SILVER.BUDGETS WHERE is_valid GROUP BY 1, 2
), actual AS (
  SELECT department, DATE_TRUNC('month', expense_date) AS month, SUM(amount) AS actual_amount
  FROM METADATA_MIRROR.SILVER.EXPENSES WHERE is_valid GROUP BY 1, 2
)
SELECT COALESCE(b.department, a.department) AS department,
       COALESCE(b.month, a.month)           AS month,
       b.budget_amount, a.actual_amount,
       b.budget_amount - a.actual_amount    AS variance_amount
FROM budget b FULL OUTER JOIN actual a ON a.department = b.department AND a.month = b.month;

-- Department totals over months that have a budget; spend outside any budget month is shown separately.
CREATE OR REPLACE VIEW BUDGET_VS_ACTUAL AS
SELECT department,
       SUM(budget_amount)                                         AS budget_amount,
       SUM(IFF(budget_amount IS NOT NULL, actual_amount, NULL))   AS actual_amount,
       SUM(budget_amount) - COALESCE(SUM(IFF(budget_amount IS NOT NULL, actual_amount, NULL)), 0) AS variance_amount,
       SUM(IFF(budget_amount IS NULL, actual_amount, NULL))       AS unbudgeted_actual_amount
FROM BUDGET_VS_ACTUAL_MONTHLY
GROUP BY department;

CREATE OR REPLACE VIEW FINANCIAL_KPIS COMMENT = 'One row of headline KPIs' AS
SELECT
  (SELECT SUM(principal_amount) FROM FACT_LOAN)                         AS total_disbursed,
  (SELECT COUNT(*) FROM FACT_LOAN WHERE status = 'ACTIVE')              AS active_loans,
  (SELECT ROUND(100 * SUM(collected_amount) / NULLIF(SUM(amount_due), 0), 2)
     FROM FACT_PAYMENT)                                                 AS collection_rate_pct,
  (SELECT ROUND(100 * COUNT_IF(status = 'DEFAULTED') / NULLIF(COUNT(*), 0), 2)
     FROM FACT_LOAN)                                                    AS default_rate_pct,
  (SELECT SUM(revenue_amount) FROM FACT_PAYMENT)                        AS total_revenue;
