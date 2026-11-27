WHENEVER SQLERROR EXIT SQL.SQLCODE
-- =====================================================================
-- 01_ora_schema.sql
-- Chạy bằng WALLET trước MỖI lần nạp một quy mô dữ liệu:
--   sqlplus wallet/Btl2026@localhost:1521/FREEPDB1 @C:/btl/oracle/sql/01_ora_schema.sql
-- Sáu bảng giống PostgreSQL. Ánh xạ kiểu (Bảng 6.1.1):
--   bigint -> NUMBER(19), text -> VARCHAR2, numeric(18,2) -> NUMBER(18,2),
--   timestamptz -> TIMESTAMP(6) với quy ước giá trị lưu là giờ UTC,
--   jsonb -> JSON (kiểu JSON gốc). Không có cột phone_last4 trong bảng:
--   bốn số cuối được tính trong khung nhìn (03_ora_security.sql).
-- Chỉ mục nền: khóa chính + chỉ mục trên khóa ngoại, giống PostgreSQL.
-- =====================================================================

DROP TABLE IF EXISTS transactions      CASCADE CONSTRAINTS PURGE;
DROP TABLE IF EXISTS wallets           CASCADE CONSTRAINTS PURGE;
DROP TABLE IF EXISTS shift_assignments CASCADE CONSTRAINTS PURGE;
DROP TABLE IF EXISTS staff             CASCADE CONSTRAINTS PURGE;
DROP TABLE IF EXISTS customers         CASCADE CONSTRAINTS PURGE;
DROP TABLE IF EXISTS branches          CASCADE CONSTRAINTS PURGE;

CREATE TABLE branches (
  branch_id   VARCHAR2(10)  PRIMARY KEY,
  branch_name VARCHAR2(100) NOT NULL
);

CREATE TABLE customers (
  customer_id NUMBER(19)    PRIMARY KEY,
  full_name   VARCHAR2(200) NOT NULL,
  branch_id   VARCHAR2(10)  NOT NULL REFERENCES branches(branch_id),
  owner_role  VARCHAR2(128) UNIQUE,
  phone       VARCHAR2(10)  NOT NULL CHECK (REGEXP_LIKE(phone, '^0[0-9]{9}$')),
  created_at  TIMESTAMP(6)  NOT NULL
);

CREATE TABLE wallets (
  wallet_id   NUMBER(19)   PRIMARY KEY,
  customer_id NUMBER(19)   NOT NULL REFERENCES customers(customer_id),
  currency    VARCHAR2(3)  DEFAULT 'VND' NOT NULL,
  opened_at   TIMESTAMP(6) NOT NULL
);

CREATE TABLE transactions (
  transaction_id NUMBER(19)    PRIMARY KEY,
  wallet_id      NUMBER(19)    NOT NULL REFERENCES wallets(wallet_id),
  occurred_at    TIMESTAMP(6)  NOT NULL,
  amount         NUMBER(18,2)  NOT NULL CHECK (amount > 0),
  tx_type        VARCHAR2(20)  NOT NULL,
  meta           JSON
);

CREATE TABLE staff (
  staff_role VARCHAR2(128) PRIMARY KEY,
  full_name  VARCHAR2(200) NOT NULL,
  staff_type VARCHAR2(10)  NOT NULL CHECK (staff_type IN ('support','kyc'))
);

CREATE TABLE shift_assignments (
  assignment_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  staff_role    VARCHAR2(128) NOT NULL REFERENCES staff(staff_role),
  branch_id     VARCHAR2(10)  NOT NULL REFERENCES branches(branch_id),
  shift_start   TIMESTAMP(6)  NOT NULL,
  shift_end     TIMESTAMP(6)  NOT NULL,
  CHECK (shift_end > shift_start)
);

CREATE INDEX ix_customers_branch ON customers (branch_id);
CREATE INDEX ix_wallets_customer ON wallets (customer_id);
CREATE INDEX ix_tx_wallet        ON transactions (wallet_id);
CREATE INDEX ix_shift_staff      ON shift_assignments (staff_role, branch_id);

SELECT table_name FROM user_tables ORDER BY table_name;
EXIT
