WHENEVER SQLERROR EXIT SQL.SQLCODE
-- =====================================================================
-- 03_ora_security.sql
-- Chạy bằng WALLET SAU khi nạp dữ liệu (load_oracle.py):
--   sqlplus wallet/Btl2026@localhost:1521/FREEPDB1 @C:/btl/oracle/sql/03_ora_security.sql
-- Kết thúc ở trạng thái C1. Gồm:
--   (1) Application Context WALLET_CTX, chỉ gói tin cậy WALLET_CTX_PKG được ghi;
--       trigger đăng nhập gọi gói để ghi danh tính và loại người dùng.
--   (2) Hàm chính sách + VPD trên CUSTOMERS (SELECT; UPDATE có update_check),
--       WALLETS và TRANSACTIONS (phạm vi "lan" qua truy vấn con).
--   (3) Khung nhìn bốn số cuối / số đầy đủ và quyền theo vai trò
--       (Oracle không có quyền SELECT theo cột như PostgreSQL).
-- =====================================================================

-- ---------- (1) Application Context và gói tin cậy ----------
CREATE OR REPLACE CONTEXT wallet_ctx USING wallet.wallet_ctx_pkg;

CREATE OR REPLACE PACKAGE wallet_ctx_pkg AUTHID DEFINER AS
  PROCEDURE init;
END wallet_ctx_pkg;
/

CREATE OR REPLACE PACKAGE BODY wallet_ctx_pkg AS
  PROCEDURE init IS
    v_user VARCHAR2(128) := LOWER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_kind VARCHAR2(20);
  BEGIN
    DBMS_SESSION.CLEAR_ALL_CONTEXT('WALLET_CTX');
    -- Nhân viên: tra bảng staff do quản trị quản lý; còn lại coi là chủ ví
    SELECT MAX(UPPER(staff_type)) INTO v_kind FROM staff WHERE staff_role = v_user;
    IF v_kind IS NULL THEN
      v_kind := 'CUSTOMER';
    END IF;
    DBMS_SESSION.SET_CONTEXT('WALLET_CTX', 'USER_NAME', v_user);
    DBMS_SESSION.SET_CONTEXT('WALLET_CTX', 'KIND', v_kind);   -- CUSTOMER | SUPPORT | KYC
  END init;
END wallet_ctx_pkg;
/

CREATE OR REPLACE TRIGGER trg_wallet_logon
AFTER LOGON ON DATABASE
BEGIN
  wallet.wallet_ctx_pkg.init;
EXCEPTION
  WHEN OTHERS THEN NULL;   -- không chặn đăng nhập nếu gói lỗi
END;
/

-- ---------- (2) Hàm chính sách ----------
-- Quản trị (WALLET, SYSTEM, SYS) nhận vị từ NULL = không giới hạn.
CREATE OR REPLACE FUNCTION f_customers_pred (p_schema VARCHAR2, p_object VARCHAR2)
RETURN VARCHAR2 AS
  c_staff CONSTANT VARCHAR2(400) :=
    'branch_id IN (SELECT s.branch_id FROM wallet.shift_assignments s ' ||
    'WHERE s.staff_role = SYS_CONTEXT(''WALLET_CTX'',''USER_NAME'') ' ||
    'AND s.shift_start <= SYS_EXTRACT_UTC(SYSTIMESTAMP) ' ||
    'AND SYS_EXTRACT_UTC(SYSTIMESTAMP) < s.shift_end)';
BEGIN
  IF SYS_CONTEXT('USERENV', 'SESSION_USER') IN ('WALLET', 'SYSTEM', 'SYS') THEN
    RETURN NULL;
  END IF;
  CASE SYS_CONTEXT('WALLET_CTX', 'KIND')
    WHEN 'CUSTOMER' THEN RETURN 'owner_role = SYS_CONTEXT(''WALLET_CTX'',''USER_NAME'')';
    WHEN 'SUPPORT'  THEN RETURN c_staff;
    WHEN 'KYC'      THEN RETURN c_staff;
    ELSE RETURN '1 = 0';
  END CASE;
END;
/

CREATE OR REPLACE FUNCTION f_wallets_pred (p_schema VARCHAR2, p_object VARCHAR2)
RETURN VARCHAR2 AS
BEGIN
  IF SYS_CONTEXT('USERENV', 'SESSION_USER') IN ('WALLET', 'SYSTEM', 'SYS') THEN
    RETURN NULL;
  END IF;
  RETURN 'customer_id IN (SELECT c.customer_id FROM wallet.customers c)';
END;
/

CREATE OR REPLACE FUNCTION f_transactions_pred (p_schema VARCHAR2, p_object VARCHAR2)
RETURN VARCHAR2 AS
BEGIN
  IF SYS_CONTEXT('USERENV', 'SESSION_USER') IN ('WALLET', 'SYSTEM', 'SYS') THEN
    RETURN NULL;
  END IF;
  RETURN 'wallet_id IN (SELECT w.wallet_id FROM wallet.wallets w)';
END;
/

-- ---------- Gắn chính sách VPD ----------
BEGIN
  FOR p IN (SELECT object_name, policy_name FROM user_policies) LOOP
    DBMS_RLS.DROP_POLICY('WALLET', p.object_name, p.policy_name);
  END LOOP;

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'WALLET', object_name => 'CUSTOMERS',
    policy_name     => 'CUST_SELECT',
    function_schema => 'WALLET', policy_function => 'F_CUSTOMERS_PRED',
    statement_types => 'SELECT',
    policy_type     => DBMS_RLS.CONTEXT_SENSITIVE);

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'WALLET', object_name => 'CUSTOMERS',
    policy_name     => 'CUST_UPDATE',
    function_schema => 'WALLET', policy_function => 'F_CUSTOMERS_PRED',
    statement_types => 'UPDATE',
    update_check    => TRUE,          -- tương đương WITH CHECK của PostgreSQL
    policy_type     => DBMS_RLS.CONTEXT_SENSITIVE);

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'WALLET', object_name => 'WALLETS',
    policy_name     => 'WAL_SELECT',
    function_schema => 'WALLET', policy_function => 'F_WALLETS_PRED',
    statement_types => 'SELECT',
    policy_type     => DBMS_RLS.CONTEXT_SENSITIVE);

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'WALLET', object_name => 'TRANSACTIONS',
    policy_name     => 'TX_SELECT',
    function_schema => 'WALLET', policy_function => 'F_TRANSACTIONS_PRED',
    statement_types => 'SELECT',
    policy_type     => DBMS_RLS.CONTEXT_SENSITIVE);
END;
/

-- ---------- (3) Khung nhìn và quyền ----------
CREATE OR REPLACE VIEW v_customers_support AS
  SELECT customer_id, full_name, branch_id, SUBSTR(phone, -4) AS phone_last4
  FROM customers;

CREATE OR REPLACE VIEW v_customers_full AS
  SELECT customer_id, full_name, branch_id, owner_role, phone,
         SUBSTR(phone, -4) AS phone_last4, created_at
  FROM customers;

GRANT SELECT ON branches     TO app_customer, app_support, app_kyc;
GRANT SELECT ON wallets      TO app_customer, app_support, app_kyc;
GRANT SELECT ON transactions TO app_customer, app_support, app_kyc;

GRANT SELECT ON v_customers_support TO app_support, app_customer, app_kyc;
GRANT SELECT ON v_customers_full    TO app_customer, app_kyc;
GRANT UPDATE (branch_id) ON v_customers_full TO app_kyc;
-- Không cấp gì trên bảng gốc CUSTOMERS và SHIFT_ASSIGNMENTS cho ba vai trò.

-- ---------- Kiểm tra (chụp cho 6.1) ----------
SELECT object_name, policy_name, sel, upd, chk_option, enable, policy_type
FROM user_policies ORDER BY object_name, policy_name;

SELECT grantee, table_name, privilege
FROM user_tab_privs_made
WHERE grantee IN ('APP_CUSTOMER','APP_SUPPORT','APP_KYC')
ORDER BY grantee, table_name, privilege;

SELECT grantee, table_name, column_name, privilege
FROM user_col_privs_made ORDER BY grantee;
EXIT
