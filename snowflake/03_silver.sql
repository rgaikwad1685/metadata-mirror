/*
03_silver.sql - cleaned, typed, de-duplicated views over Bronze.
Views (not tables) keep the scaffold simple: no refresh step needed.
TODO: switch to dynamic tables if query speed becomes a problem.
*/
USE SCHEMA METADATA_MIRROR.SILVER;

CREATE OR REPLACE VIEW CUSTOMERS COMMENT = 'One row per customer, typed' AS
SELECT
  TRIM(customer_id)                          AS customer_id,
  INITCAP(TRIM(full_name))                   AS full_name,
  LOWER(TRIM(email))                         AS email,
  TRIM(phone)                                AS phone,
  UPPER(TRIM(pan_number))                    AS pan_number,
  TRY_TO_DATE(date_of_birth)                 AS date_of_birth,
  INITCAP(TRIM(city))                        AS city,
  INITCAP(TRIM(state))                       AS state,
  UPPER(TRIM(customer_segment))              AS customer_segment,
  TRY_TO_NUMBER(credit_score)                AS credit_score,
  TRY_TO_DATE(created_at)                    AS created_at,
  _loaded_at
FROM METADATA_MIRROR.BRONZE.RAW_CUSTOMERS
QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(customer_id) ORDER BY _loaded_at DESC) = 1;

CREATE OR REPLACE VIEW LOANS COMMENT = 'One row per loan, typed' AS
SELECT
  TRIM(loan_id)                              AS loan_id,
  TRIM(customer_id)                          AS customer_id,
  UPPER(TRIM(loan_type))                     AS loan_type,
  TRY_TO_NUMBER(principal_amount, 18, 2)     AS principal_amount,
  TRY_TO_NUMBER(interest_rate, 5, 2)         AS interest_rate,
  TRY_TO_NUMBER(tenure_months)               AS tenure_months,
  TRY_TO_DATE(start_date)                    AS start_date,
  UPPER(TRIM(status))                        AS status,
  _loaded_at
FROM METADATA_MIRROR.BRONZE.RAW_LOANS
QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(loan_id) ORDER BY _loaded_at DESC) = 1;

CREATE OR REPLACE VIEW PAYMENTS COMMENT = 'One row per payment, typed' AS
SELECT
  TRIM(payment_id)                           AS payment_id,
  TRIM(loan_id)                              AS loan_id,
  TRY_TO_DATE(due_date)                      AS due_date,
  TRY_TO_DATE(payment_date)                  AS payment_date,
  TRY_TO_NUMBER(amount_due, 18, 2)           AS amount_due,
  TRY_TO_NUMBER(amount_paid, 18, 2)          AS amount_paid,
  UPPER(TRIM(payment_method))                AS payment_method,
  DATEDIFF('day', TRY_TO_DATE(due_date), TRY_TO_DATE(payment_date)) AS days_late,
  _loaded_at
FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS
QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(payment_id) ORDER BY _loaded_at DESC) = 1;

CREATE OR REPLACE VIEW EXPENSES COMMENT = 'One row per expense, typed' AS
SELECT
  TRIM(expense_id)                           AS expense_id,
  UPPER(TRIM(department))                    AS department,
  UPPER(TRIM(category))                      AS category,
  TRY_TO_NUMBER(amount, 18, 2)               AS amount,
  TRY_TO_DATE(expense_date)                  AS expense_date,
  TRIM(vendor)                               AS vendor,
  _loaded_at
FROM METADATA_MIRROR.BRONZE.RAW_EXPENSES
QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(expense_id) ORDER BY _loaded_at DESC) = 1;

CREATE OR REPLACE VIEW BUDGETS COMMENT = 'One row per department per month' AS
SELECT
  TRIM(budget_id)                            AS budget_id,
  UPPER(TRIM(department))                    AS department,
  TRY_TO_DATE(budget_month)                  AS budget_month,
  TRY_TO_NUMBER(budget_amount, 18, 2)        AS budget_amount,
  _loaded_at
FROM METADATA_MIRROR.BRONZE.RAW_BUDGETS
QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(budget_id) ORDER BY _loaded_at DESC) = 1;
