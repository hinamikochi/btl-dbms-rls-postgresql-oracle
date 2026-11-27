-- =====================================================================
-- 01_schema.sql
-- Chạy bằng postgres trong TỪNG CSDL (wallet_100k, rồi wallet_1m).
-- Tạo sáu bảng của lược đồ ví điện tử (Hình 3.1) và các chỉ mục nền.
-- Chỉ mục nền = khóa chính + chỉ mục trên khóa ngoại; C0 và C1 dùng chung.
-- =====================================================================

DROP SCHEMA IF EXISTS wallet CASCADE;
DROP SCHEMA IF EXISTS lab CASCADE;
CREATE SCHEMA wallet;   -- dữ liệu nghiệp vụ
CREATE SCHEMA lab;      -- hàm phụ trợ sinh dữ liệu (chỉ quản trị dùng)

CREATE TABLE wallet.branches (
  branch_id   text PRIMARY KEY,
  branch_name text NOT NULL
);

CREATE TABLE wallet.customers (
  customer_id bigint PRIMARY KEY,
  full_name   text   NOT NULL,
  branch_id   text   NOT NULL REFERENCES wallet.branches(branch_id),
  owner_role  text   UNIQUE,                       -- tên đăng nhập của chủ hồ sơ
  phone       text   NOT NULL CHECK (phone ~ '^0[0-9]{9}$'),
  phone_last4 text   GENERATED ALWAYS AS (right(phone, 4)) STORED,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE wallet.wallets (
  wallet_id   bigint PRIMARY KEY,
  customer_id bigint NOT NULL REFERENCES wallet.customers(customer_id),
  currency    text   NOT NULL DEFAULT 'VND',
  opened_at   timestamptz NOT NULL
);

CREATE TABLE wallet.transactions (
  transaction_id bigint PRIMARY KEY,
  wallet_id      bigint NOT NULL REFERENCES wallet.wallets(wallet_id),
  occurred_at    timestamptz NOT NULL,
  amount         numeric(18,2) NOT NULL CHECK (amount > 0),
  tx_type        text NOT NULL,
  meta           jsonb
);

CREATE TABLE wallet.staff (
  staff_role text PRIMARY KEY,                       -- tên đăng nhập của nhân viên
  full_name  text NOT NULL,
  staff_type text NOT NULL CHECK (staff_type IN ('support','kyc'))
);

CREATE TABLE wallet.shift_assignments (
  assignment_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  staff_role    text NOT NULL REFERENCES wallet.staff(staff_role),
  branch_id     text NOT NULL REFERENCES wallet.branches(branch_id),
  shift_start   timestamptz NOT NULL,
  shift_end     timestamptz NOT NULL,
  CHECK (shift_end > shift_start)                    -- ca là khoảng [đầu, cuối)
);

-- Chỉ mục nền trên khóa ngoại
CREATE INDEX ix_customers_branch  ON wallet.customers (branch_id);
CREATE INDEX ix_wallets_customer  ON wallet.wallets (customer_id);
CREATE INDEX ix_tx_wallet         ON wallet.transactions (wallet_id);
CREATE INDEX ix_shift_staff       ON wallet.shift_assignments (staff_role, branch_id);

\echo 'Đã tạo lược đồ. Các bảng:'
\dt wallet.*
