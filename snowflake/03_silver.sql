/*
03_silver.sql - cleaned, typed, validated views over Bronze.
Views (not tables) keep the scaffold simple: no refresh step needed.
TODO: switch to dynamic tables if query speed becomes a problem.

Window 3 contract (brief D3):
- Silver keeps EVERY Bronze row, so Bronze -> Silver row counts reconcile exactly.
- Blank strings become NULL; casts use TRY_ functions and a failed cast is a named rule.
- is_valid = no rule failed. invalid_reason lists rule IDs only (never field values / PII).
- record_disposition: ACCEPTED, INVALID, or SUPERSEDED (a later occurrence of the same key).
- Duplicates rank by _loaded_at DESC, _source_file DESC, then a hash of the business
  columns, so equal-load conflicts resolve deterministically.
- Gold must read is_valid rows only. Early payment (negative days_late) is valid.
*/
USE SCHEMA METADATA_MIRROR.SILVER;

CREATE OR REPLACE VIEW CUSTOMERS COMMENT = 'Every Bronze customer row, typed and flagged; valid rows are one per customer' AS
WITH src AS (
  SELECT
    NULLIF(TRIM(customer_id), '')              AS customer_id,
    INITCAP(NULLIF(TRIM(full_name), ''))       AS full_name,
    LOWER(NULLIF(TRIM(email), ''))             AS email,
    NULLIF(TRIM(phone), '')                    AS phone,
    UPPER(NULLIF(TRIM(pan_number), ''))        AS pan_number,
    NULLIF(TRIM(date_of_birth), '')            AS date_of_birth_raw,
    TRY_TO_DATE(NULLIF(TRIM(date_of_birth), '')) AS date_of_birth,
    INITCAP(NULLIF(TRIM(city), ''))            AS city,
    INITCAP(NULLIF(TRIM(state), ''))           AS state,
    UPPER(NULLIF(TRIM(customer_segment), ''))  AS customer_segment,
    NULLIF(TRIM(credit_score), '')             AS credit_score_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(credit_score), '')) AS credit_score,
    NULLIF(TRIM(created_at), '')               AS created_at_raw,
    TRY_TO_DATE(NULLIF(TRIM(created_at), ''))  AS created_at,
    _source_file,
    _loaded_at,
    HASH(full_name, email, phone, pan_number, date_of_birth, city, state,
         customer_segment, credit_score, created_at) AS _row_hash
  FROM METADATA_MIRROR.BRONZE.RAW_CUSTOMERS
), ranked AS (
  SELECT *,
    IFF(customer_id IS NULL, NULL, ROW_NUMBER() OVER (
      PARTITION BY customer_id ORDER BY _loaded_at DESC, _source_file DESC NULLS LAST, _row_hash DESC)) AS dup_rank
  FROM src
), checked AS (
  SELECT *,
    NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
      IFF(customer_id IS NULL, 'CUSTOMER_ID_MISSING', NULL),
      IFF(dup_rank > 1, 'CUSTOMER_ID_DUPLICATE', NULL),
      IFF(full_name IS NULL, 'FULL_NAME_MISSING', NULL),
      IFF(date_of_birth_raw IS NOT NULL AND date_of_birth IS NULL, 'DATE_OF_BIRTH_INVALID', NULL),
      IFF(customer_segment IS NULL, 'CUSTOMER_SEGMENT_MISSING', NULL),
      IFF(customer_segment NOT IN ('RETAIL', 'SME'), 'CUSTOMER_SEGMENT_INVALID', NULL),
      IFF(credit_score_raw IS NULL, 'CREDIT_SCORE_MISSING', NULL),
      IFF(credit_score_raw IS NOT NULL AND credit_score IS NULL, 'CREDIT_SCORE_INVALID', NULL),
      IFF(credit_score NOT BETWEEN 300 AND 900, 'CREDIT_SCORE_OUT_OF_RANGE', NULL),
      IFF(created_at_raw IS NOT NULL AND created_at IS NULL, 'CREATED_AT_INVALID', NULL)
    ), '; '), '') AS invalid_reason
  FROM ranked
)
SELECT
  customer_id, full_name, email, phone, pan_number, date_of_birth, city, state,
  customer_segment, credit_score, created_at,
  invalid_reason IS NULL                     AS is_valid,
  invalid_reason,
  CASE WHEN dup_rank > 1 THEN 'SUPERSEDED' WHEN invalid_reason IS NOT NULL THEN 'INVALID' ELSE 'ACCEPTED' END AS record_disposition,
  'W3-SILVER-1'                              AS rule_version,
  _source_file,
  _loaded_at
FROM checked;

CREATE OR REPLACE VIEW LOANS COMMENT = 'Every Bronze loan row, typed and flagged; valid rows are one per loan' AS
WITH customer_keys AS (
  SELECT DISTINCT NULLIF(TRIM(customer_id), '') AS customer_id
  FROM METADATA_MIRROR.BRONZE.RAW_CUSTOMERS
  WHERE NULLIF(TRIM(customer_id), '') IS NOT NULL
), src AS (
  SELECT
    NULLIF(TRIM(l.loan_id), '')                AS loan_id,
    NULLIF(TRIM(l.customer_id), '')            AS customer_id,
    UPPER(NULLIF(TRIM(l.loan_type), ''))       AS loan_type,
    NULLIF(TRIM(l.principal_amount), '')       AS principal_amount_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(l.principal_amount), ''), 18, 2) AS principal_amount,
    NULLIF(TRIM(l.interest_rate), '')          AS interest_rate_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(l.interest_rate), ''), 5, 2) AS interest_rate,
    NULLIF(TRIM(l.tenure_months), '')          AS tenure_months_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(l.tenure_months), '')) AS tenure_months,
    NULLIF(TRIM(l.start_date), '')             AS start_date_raw,
    TRY_TO_DATE(NULLIF(TRIM(l.start_date), '')) AS start_date,
    UPPER(NULLIF(TRIM(l.status), ''))          AS status,
    l._source_file,
    l._loaded_at,
    HASH(l.customer_id, l.loan_type, l.principal_amount, l.interest_rate,
         l.tenure_months, l.start_date, l.status) AS _row_hash
  FROM METADATA_MIRROR.BRONZE.RAW_LOANS l
), ranked AS (
  SELECT s.*,
    IFF(s.loan_id IS NULL, NULL, ROW_NUMBER() OVER (
      PARTITION BY s.loan_id ORDER BY s._loaded_at DESC, s._source_file DESC NULLS LAST, s._row_hash DESC)) AS dup_rank,
    c.customer_id IS NOT NULL                  AS customer_exists
  FROM src s
  LEFT JOIN customer_keys c ON c.customer_id = s.customer_id
), checked AS (
  SELECT *,
    NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
      IFF(loan_id IS NULL, 'LOAN_ID_MISSING', NULL),
      IFF(dup_rank > 1, 'LOAN_ID_DUPLICATE', NULL),
      IFF(customer_id IS NULL, 'CUSTOMER_ID_MISSING', NULL),
      IFF(customer_id IS NOT NULL AND NOT customer_exists, 'CUSTOMER_ID_ORPHAN', NULL),
      IFF(loan_type IS NULL, 'LOAN_TYPE_MISSING', NULL),
      IFF(loan_type NOT IN ('PERSONAL', 'BUSINESS'), 'LOAN_TYPE_INVALID', NULL),
      IFF(principal_amount_raw IS NULL, 'PRINCIPAL_AMOUNT_MISSING', NULL),
      IFF(principal_amount_raw IS NOT NULL AND principal_amount IS NULL, 'PRINCIPAL_AMOUNT_INVALID', NULL),
      IFF(principal_amount <= 0, 'PRINCIPAL_AMOUNT_NOT_POSITIVE', NULL),
      IFF(interest_rate_raw IS NULL, 'INTEREST_RATE_MISSING', NULL),
      IFF(interest_rate_raw IS NOT NULL AND interest_rate IS NULL, 'INTEREST_RATE_INVALID', NULL),
      IFF(interest_rate < 0, 'INTEREST_RATE_NEGATIVE', NULL),
      IFF(tenure_months_raw IS NULL, 'TENURE_MONTHS_MISSING', NULL),
      IFF(tenure_months_raw IS NOT NULL AND tenure_months IS NULL, 'TENURE_MONTHS_INVALID', NULL),
      IFF(tenure_months <= 0, 'TENURE_MONTHS_NOT_POSITIVE', NULL),
      IFF(start_date_raw IS NULL, 'START_DATE_MISSING', NULL),
      IFF(start_date_raw IS NOT NULL AND start_date IS NULL, 'START_DATE_INVALID', NULL),
      IFF(status IS NULL, 'STATUS_MISSING', NULL),
      IFF(status NOT IN ('ACTIVE', 'CLOSED', 'DEFAULTED'), 'STATUS_INVALID', NULL)
    ), '; '), '') AS invalid_reason
  FROM ranked
)
SELECT
  loan_id, customer_id, loan_type, principal_amount, interest_rate, tenure_months,
  start_date, status,
  invalid_reason IS NULL                     AS is_valid,
  invalid_reason,
  CASE WHEN dup_rank > 1 THEN 'SUPERSEDED' WHEN invalid_reason IS NOT NULL THEN 'INVALID' ELSE 'ACCEPTED' END AS record_disposition,
  'W3-SILVER-1'                              AS rule_version,
  _source_file,
  _loaded_at
FROM checked;

CREATE OR REPLACE VIEW PAYMENTS COMMENT = 'Every Bronze payment attempt, typed and flagged; valid rows are one per payment_id' AS
WITH loan_keys AS (
  SELECT DISTINCT NULLIF(TRIM(loan_id), '') AS loan_id
  FROM METADATA_MIRROR.BRONZE.RAW_LOANS
  WHERE NULLIF(TRIM(loan_id), '') IS NOT NULL
), src AS (
  SELECT
    NULLIF(TRIM(p.payment_id), '')             AS payment_id,
    NULLIF(TRIM(p.loan_id), '')                AS loan_id,
    NULLIF(TRIM(p.due_date), '')               AS due_date_raw,
    TRY_TO_DATE(NULLIF(TRIM(p.due_date), ''))  AS due_date,
    NULLIF(TRIM(p.payment_date), '')           AS payment_date_raw,
    TRY_TO_DATE(NULLIF(TRIM(p.payment_date), '')) AS payment_date,
    NULLIF(TRIM(p.amount_due), '')             AS amount_due_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(p.amount_due), ''), 18, 2) AS amount_due,
    NULLIF(TRIM(p.amount_paid), '')            AS amount_paid_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(p.amount_paid), ''), 18, 2) AS amount_paid,
    UPPER(NULLIF(TRIM(p.payment_method), ''))  AS payment_method,
    UPPER(NULLIF(TRIM(p.payment_status), ''))  AS payment_status,
    NULLIF(TRIM(p.interest_paid), '')          AS interest_paid_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(p.interest_paid), ''), 18, 2) AS interest_paid,
    NULLIF(TRIM(p.principal_paid), '')         AS principal_paid_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(p.principal_paid), ''), 18, 2) AS principal_paid,
    NULLIF(TRIM(p.late_fee_paid), '')          AS late_fee_paid_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(p.late_fee_paid), ''), 18, 2) AS late_fee_paid,
    p._source_file,
    p._loaded_at,
    HASH(p.loan_id, p.due_date, p.payment_date, p.amount_due, p.amount_paid, p.payment_method,
         p.payment_status, p.interest_paid, p.principal_paid, p.late_fee_paid) AS _row_hash
  FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS p
), ranked AS (
  SELECT s.*,
    IFF(s.payment_id IS NULL, NULL, ROW_NUMBER() OVER (
      PARTITION BY s.payment_id ORDER BY s._loaded_at DESC, s._source_file DESC NULLS LAST, s._row_hash DESC)) AS dup_rank,
    k.loan_id IS NOT NULL                      AS loan_exists
  FROM src s
  LEFT JOIN loan_keys k ON k.loan_id = s.loan_id
), checked AS (
  SELECT *,
    NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
      IFF(payment_id IS NULL, 'PAYMENT_ID_MISSING', NULL),
      IFF(dup_rank > 1, 'PAYMENT_ID_DUPLICATE', NULL),
      IFF(loan_id IS NULL, 'LOAN_ID_MISSING', NULL),
      IFF(loan_id IS NOT NULL AND NOT loan_exists, 'LOAN_ID_ORPHAN', NULL),
      IFF(due_date_raw IS NULL, 'DUE_DATE_MISSING', NULL),
      IFF(due_date_raw IS NOT NULL AND due_date IS NULL, 'DUE_DATE_INVALID', NULL),
      IFF(payment_date_raw IS NULL, 'PAYMENT_DATE_MISSING', NULL),
      IFF(payment_date_raw IS NOT NULL AND payment_date IS NULL, 'PAYMENT_DATE_INVALID', NULL),
      IFF(amount_due_raw IS NULL, 'AMOUNT_DUE_MISSING', NULL),
      IFF(amount_due_raw IS NOT NULL AND amount_due IS NULL, 'AMOUNT_DUE_INVALID', NULL),
      IFF(amount_due <= 0, 'AMOUNT_DUE_NOT_POSITIVE', NULL),
      IFF(amount_paid_raw IS NULL, 'AMOUNT_PAID_MISSING', NULL),
      IFF(amount_paid_raw IS NOT NULL AND amount_paid IS NULL, 'AMOUNT_PAID_INVALID', NULL),
      IFF(amount_paid < 0, 'AMOUNT_PAID_NEGATIVE', NULL),
      IFF(payment_method IS NULL, 'PAYMENT_METHOD_MISSING', NULL),
      IFF(payment_method NOT IN ('UPI', 'NEFT', 'AUTO_DEBIT', 'CHEQUE'), 'PAYMENT_METHOD_INVALID', NULL),
      IFF(payment_status IS NULL, 'PAYMENT_STATUS_MISSING', NULL),
      IFF(payment_status NOT IN ('SUCCESS', 'FAILED', 'REVERSED'), 'PAYMENT_STATUS_INVALID', NULL),
      IFF(interest_paid_raw IS NULL, 'INTEREST_PAID_MISSING', NULL),
      IFF(interest_paid_raw IS NOT NULL AND interest_paid IS NULL, 'INTEREST_PAID_INVALID', NULL),
      IFF(principal_paid_raw IS NULL, 'PRINCIPAL_PAID_MISSING', NULL),
      IFF(principal_paid_raw IS NOT NULL AND principal_paid IS NULL, 'PRINCIPAL_PAID_INVALID', NULL),
      IFF(late_fee_paid_raw IS NULL, 'LATE_FEE_PAID_MISSING', NULL),
      IFF(late_fee_paid_raw IS NOT NULL AND late_fee_paid IS NULL, 'LATE_FEE_PAID_INVALID', NULL),
      IFF(LEAST(interest_paid, principal_paid, late_fee_paid) < 0, 'COMPONENT_NEGATIVE', NULL),
      IFF(payment_status IN ('FAILED', 'REVERSED')
          AND (interest_paid <> 0 OR principal_paid <> 0 OR late_fee_paid <> 0), 'UNSUCCESSFUL_COMPONENT_NONZERO', NULL),
      IFF(payment_status = 'SUCCESS'
          AND ABS(interest_paid + principal_paid + late_fee_paid - amount_paid) > 0.01, 'COMPONENTS_NOT_EQUAL_AMOUNT_PAID', NULL),
      IFF(late_fee_paid > 0 AND payment_date <= due_date, 'LATE_FEE_ON_TIME_PAYMENT', NULL)
    ), '; '), '') AS invalid_reason
  FROM ranked
)
SELECT
  payment_id, loan_id, due_date, payment_date, amount_due, amount_paid, payment_method,
  payment_status, interest_paid, principal_paid, late_fee_paid,
  DATEDIFF('day', due_date, payment_date)    AS days_late,
  invalid_reason IS NULL                     AS is_valid,
  invalid_reason,
  CASE WHEN dup_rank > 1 THEN 'SUPERSEDED' WHEN invalid_reason IS NOT NULL THEN 'INVALID' ELSE 'ACCEPTED' END AS record_disposition,
  'W3-SILVER-1'                              AS rule_version,
  _source_file,
  _loaded_at
FROM checked;

CREATE OR REPLACE VIEW EXPENSES COMMENT = 'Every Bronze expense row, typed and flagged; valid rows are one per expense' AS
WITH src AS (
  SELECT
    NULLIF(TRIM(expense_id), '')               AS expense_id,
    UPPER(NULLIF(TRIM(department), ''))        AS department,
    UPPER(NULLIF(TRIM(category), ''))          AS category,
    NULLIF(TRIM(amount), '')                   AS amount_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(amount), ''), 18, 2) AS amount,
    NULLIF(TRIM(expense_date), '')             AS expense_date_raw,
    TRY_TO_DATE(NULLIF(TRIM(expense_date), '')) AS expense_date,
    NULLIF(TRIM(vendor), '')                   AS vendor,
    _source_file,
    _loaded_at,
    HASH(department, category, amount, expense_date, vendor) AS _row_hash
  FROM METADATA_MIRROR.BRONZE.RAW_EXPENSES
), ranked AS (
  SELECT *,
    IFF(expense_id IS NULL, NULL, ROW_NUMBER() OVER (
      PARTITION BY expense_id ORDER BY _loaded_at DESC, _source_file DESC NULLS LAST, _row_hash DESC)) AS dup_rank
  FROM src
), checked AS (
  SELECT *,
    NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
      IFF(expense_id IS NULL, 'EXPENSE_ID_MISSING', NULL),
      IFF(dup_rank > 1, 'EXPENSE_ID_DUPLICATE', NULL),
      IFF(department IS NULL, 'DEPARTMENT_MISSING', NULL),
      IFF(department NOT IN ('OPERATIONS', 'TECHNOLOGY', 'MARKETING', 'RISK', 'HR', 'FINANCE'), 'DEPARTMENT_INVALID', NULL),
      IFF(category IS NULL, 'CATEGORY_MISSING', NULL),
      IFF(category NOT IN ('SALARIES', 'SOFTWARE', 'CLOUD', 'TRAVEL', 'OFFICE', 'MARKETING'), 'CATEGORY_INVALID', NULL),
      IFF(amount_raw IS NULL, 'AMOUNT_MISSING', NULL),
      IFF(amount_raw IS NOT NULL AND amount IS NULL, 'AMOUNT_INVALID', NULL),
      IFF(amount <= 0, 'AMOUNT_NOT_POSITIVE', NULL),
      IFF(expense_date_raw IS NULL, 'EXPENSE_DATE_MISSING', NULL),
      IFF(expense_date_raw IS NOT NULL AND expense_date IS NULL, 'EXPENSE_DATE_INVALID', NULL)
    ), '; '), '') AS invalid_reason
  FROM ranked
)
SELECT
  expense_id, department, category, amount, expense_date, vendor,
  invalid_reason IS NULL                     AS is_valid,
  invalid_reason,
  CASE WHEN dup_rank > 1 THEN 'SUPERSEDED' WHEN invalid_reason IS NOT NULL THEN 'INVALID' ELSE 'ACCEPTED' END AS record_disposition,
  'W3-SILVER-1'                              AS rule_version,
  _source_file,
  _loaded_at
FROM checked;

CREATE OR REPLACE VIEW BUDGETS COMMENT = 'Every Bronze budget row, typed and flagged; valid rows are one per department per month' AS
WITH src AS (
  SELECT
    NULLIF(TRIM(budget_id), '')                AS budget_id,
    UPPER(NULLIF(TRIM(department), ''))        AS department,
    NULLIF(TRIM(budget_month), '')             AS budget_month_raw,
    TRY_TO_DATE(NULLIF(TRIM(budget_month), '')) AS budget_month,
    NULLIF(TRIM(budget_amount), '')            AS budget_amount_raw,
    TRY_TO_NUMBER(NULLIF(TRIM(budget_amount), ''), 18, 2) AS budget_amount,
    _source_file,
    _loaded_at,
    HASH(department, budget_month, budget_amount) AS _row_hash
  FROM METADATA_MIRROR.BRONZE.RAW_BUDGETS
), ranked AS (
  SELECT *,
    IFF(budget_id IS NULL, NULL, ROW_NUMBER() OVER (
      PARTITION BY budget_id ORDER BY _loaded_at DESC, _source_file DESC NULLS LAST, _row_hash DESC)) AS dup_rank,
    -- Business grain (D3): one budget per department + month, across budget_ids.
    IFF(department IS NULL OR budget_month IS NULL, NULL, ROW_NUMBER() OVER (
      PARTITION BY department, budget_month ORDER BY _loaded_at DESC, _source_file DESC NULLS LAST, budget_id DESC NULLS LAST, _row_hash DESC)) AS grain_rank
  FROM src
), checked AS (
  SELECT *,
    NULLIF(ARRAY_TO_STRING(ARRAY_CONSTRUCT_COMPACT(
      IFF(budget_id IS NULL, 'BUDGET_ID_MISSING', NULL),
      IFF(dup_rank > 1, 'BUDGET_ID_DUPLICATE', NULL),
      IFF(grain_rank > 1, 'BUDGET_GRAIN_DUPLICATE', NULL),
      IFF(department IS NULL, 'DEPARTMENT_MISSING', NULL),
      IFF(department NOT IN ('OPERATIONS', 'TECHNOLOGY', 'MARKETING', 'RISK', 'HR', 'FINANCE'), 'DEPARTMENT_INVALID', NULL),
      IFF(budget_month_raw IS NULL, 'BUDGET_MONTH_MISSING', NULL),
      IFF(budget_month_raw IS NOT NULL AND budget_month IS NULL, 'BUDGET_MONTH_INVALID', NULL),
      IFF(budget_month <> DATE_TRUNC('month', budget_month), 'BUDGET_MONTH_NOT_MONTH_START', NULL),
      IFF(budget_amount_raw IS NULL, 'BUDGET_AMOUNT_MISSING', NULL),
      IFF(budget_amount_raw IS NOT NULL AND budget_amount IS NULL, 'BUDGET_AMOUNT_INVALID', NULL),
      IFF(budget_amount <= 0, 'BUDGET_AMOUNT_NOT_POSITIVE', NULL)
    ), '; '), '') AS invalid_reason
  FROM ranked
)
SELECT
  budget_id, department, budget_month, budget_amount,
  invalid_reason IS NULL                     AS is_valid,
  invalid_reason,
  CASE WHEN dup_rank > 1 OR grain_rank > 1 THEN 'SUPERSEDED' WHEN invalid_reason IS NOT NULL THEN 'INVALID' ELSE 'ACCEPTED' END AS record_disposition,
  'W3-SILVER-1'                              AS rule_version,
  _source_file,
  _loaded_at
FROM checked;
