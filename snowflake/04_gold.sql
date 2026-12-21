/*
04_gold.sql - business-ready tables and metrics used by the app.
Column names here must match services/finance_service.py.
*/
USE SCHEMA METADATA_MIRROR.GOLD;

CREATE OR REPLACE VIEW DIM_CUSTOMER AS
SELECT customer_id, full_name, email, phone, pan_number, date_of_birth,
       city, state, customer_segment, credit_score, created_at
FROM METADATA_MIRROR.SILVER.CUSTOMERS;

CREATE OR REPLACE VIEW FACT_LOAN AS
SELECT l.loan_id, l.customer_id, c.customer_segment, l.loan_type, l.principal_amount,
       l.interest_rate, l.tenure_months, l.start_date, l.status
FROM METADATA_MIRROR.SILVER.LOANS l
LEFT JOIN METADATA_MIRROR.SILVER.CUSTOMERS c ON c.customer_id = l.customer_id;

CREATE OR REPLACE VIEW FACT_PAYMENT AS
SELECT p.payment_id, p.loan_id, l.loan_type, p.due_date, p.payment_date,
       p.amount_due, p.amount_paid, p.days_late, p.payment_method,
       (p.days_late > 0) AS is_late
FROM METADATA_MIRROR.SILVER.PAYMENTS p
LEFT JOIN METADATA_MIRROR.SILVER.LOANS l ON l.loan_id = p.loan_id;

CREATE OR REPLACE VIEW LOAN_PORTFOLIO_SUMMARY AS
SELECT loan_type, status, COUNT(*) AS loan_count, SUM(principal_amount) AS total_principal
FROM FACT_LOAN
GROUP BY loan_type, status;

CREATE OR REPLACE VIEW MONTHLY_COLLECTIONS AS
SELECT DATE_TRUNC('month', due_date) AS payment_month,
       SUM(amount_due)  AS amount_due,
       SUM(amount_paid) AS amount_collected
FROM FACT_PAYMENT
GROUP BY payment_month;

CREATE OR REPLACE VIEW BUDGET_VS_ACTUAL AS
WITH budget AS (
  SELECT department, SUM(budget_amount) AS budget_amount
  FROM METADATA_MIRROR.SILVER.BUDGETS GROUP BY department
), actual AS (
  SELECT department, SUM(amount) AS actual_amount
  FROM METADATA_MIRROR.SILVER.EXPENSES GROUP BY department
)
SELECT COALESCE(b.department, a.department) AS department,
       b.budget_amount, a.actual_amount,
       b.budget_amount - a.actual_amount AS variance_amount
FROM budget b FULL OUTER JOIN actual a ON a.department = b.department;

CREATE OR REPLACE VIEW FINANCIAL_KPIS COMMENT = 'One row of headline KPIs' AS
SELECT
  (SELECT SUM(principal_amount) FROM FACT_LOAN)                         AS total_disbursed,
  (SELECT COUNT(*) FROM FACT_LOAN WHERE status = 'ACTIVE')              AS active_loans,
  (SELECT ROUND(100 * SUM(amount_paid) / NULLIF(SUM(amount_due), 0), 2)
     FROM FACT_PAYMENT)                                                 AS collection_rate_pct,
  (SELECT ROUND(100 * COUNT_IF(status = 'DEFAULTED') / NULLIF(COUNT(*), 0), 2)
     FROM FACT_LOAN)                                                    AS default_rate_pct;
