-- =====================================================================
-- 03_security_policies.sql
-- Chạy bằng postgres trong từng CSDL, SAU 02_load_data.sql.
-- Cấp đặc quyền và tạo chính sách RLS. Kết thúc ở trạng thái C1.
-- Bảng thuộc sở hữu postgres (siêu người dùng, luôn bỏ qua RLS); các tài khoản
-- thử nghiệm không sở hữu bảng, không phải superuser nên luôn chịu chính sách.
-- Mọi kết luận về RLS lấy từ phiên đăng nhập bằng các tài khoản thử, KHÔNG lấy từ postgres.
-- =====================================================================

-- ---------- Lớp 1: đặc quyền đối tượng và đặc quyền cột ----------
REVOKE ALL ON SCHEMA wallet FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA wallet FROM PUBLIC;
GRANT USAGE ON SCHEMA wallet TO app_customer, app_support, app_kyc;

GRANT SELECT ON wallet.branches     TO app_customer, app_support, app_kyc;
GRANT SELECT ON wallet.wallets      TO app_customer, app_support, app_kyc;
GRANT SELECT ON wallet.transactions TO app_customer, app_support, app_kyc;
-- Chủ ví được tạo giao dịch (chính sách INSERT bên dưới chỉ cho tạo trên ví của mình)
GRANT INSERT ON wallet.transactions TO app_customer;

-- Chủ ví và KYC đọc mọi cột của hồ sơ (kể cả phone); KYC được sửa chi nhánh
GRANT SELECT ON wallet.customers TO app_customer, app_kyc;
GRANT UPDATE (branch_id) ON wallet.customers TO app_kyc;

-- Hỗ trợ: chỉ các cột không nhạy cảm, có phone_last4 nhưng KHÔNG có phone
GRANT SELECT (customer_id, full_name, branch_id, phone_last4)
  ON wallet.customers TO app_support;

-- Nhân viên được đọc ca của chính mình (lọc bằng RLS bên dưới)
GRANT SELECT ON wallet.shift_assignments TO app_support, app_kyc;

-- ---------- Lớp 2: chính sách bảo mật mức dòng ----------
-- Xóa chính sách cũ (nếu chạy lại script)
DROP POLICY IF EXISTS sa_self        ON wallet.shift_assignments;
DROP POLICY IF EXISTS c_owner_select ON wallet.customers;
DROP POLICY IF EXISTS c_staff_select ON wallet.customers;
DROP POLICY IF EXISTS c_kyc_update   ON wallet.customers;
DROP POLICY IF EXISTS w_visible      ON wallet.wallets;
DROP POLICY IF EXISTS t_visible      ON wallet.transactions;
DROP POLICY IF EXISTS t_owner_insert ON wallet.transactions;

ALTER TABLE wallet.shift_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.customers         ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.wallets           ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.transactions      ENABLE ROW LEVEL SECURITY;

-- Nhân viên chỉ thấy dòng phân công của chính mình
CREATE POLICY sa_self ON wallet.shift_assignments
  FOR SELECT TO app_support, app_kyc
  USING (staff_role = current_user);

-- Chủ ví thấy hồ sơ của mình
CREATE POLICY c_owner_select ON wallet.customers
  FOR SELECT TO app_customer
  USING (owner_role = current_user);

-- Nhân viên thấy hồ sơ thuộc chi nhánh mình đang trong ca: đầu <= now() < cuối
CREATE POLICY c_staff_select ON wallet.customers
  FOR SELECT TO app_support, app_kyc
  USING (EXISTS (
    SELECT 1 FROM wallet.shift_assignments s
    WHERE s.staff_role = current_user
      AND s.branch_id  = customers.branch_id
      AND s.shift_start <= now() AND now() < s.shift_end));

-- KYC: dòng cũ phải trong phạm vi (USING) và giá trị mới cũng phải trong phạm vi (WITH CHECK)
CREATE POLICY c_kyc_update ON wallet.customers
  FOR UPDATE TO app_kyc
  USING (EXISTS (
    SELECT 1 FROM wallet.shift_assignments s
    WHERE s.staff_role = current_user
      AND s.branch_id  = customers.branch_id
      AND s.shift_start <= now() AND now() < s.shift_end))
  WITH CHECK (EXISTS (
    SELECT 1 FROM wallet.shift_assignments s
    WHERE s.staff_role = current_user
      AND s.branch_id  = customers.branch_id
      AND s.shift_start <= now() AND now() < s.shift_end));

-- Ví và giao dịch "kế thừa" phạm vi: truy vấn con bên trong chính sách cũng
-- chịu RLS của bảng nó đọc, nên ví chỉ hiện khi hồ sơ chủ ví được phép thấy,
-- và giao dịch chỉ hiện khi ví được phép thấy.
CREATE POLICY w_visible ON wallet.wallets
  FOR SELECT TO app_customer, app_support, app_kyc
  USING (EXISTS (SELECT 1 FROM wallet.customers c
                 WHERE c.customer_id = wallets.customer_id));

CREATE POLICY t_visible ON wallet.transactions
  FOR SELECT TO app_customer, app_support, app_kyc
  USING (EXISTS (SELECT 1 FROM wallet.wallets w
                 WHERE w.wallet_id = transactions.wallet_id));

-- Chủ ví chỉ được TẠO giao dịch trên ví mà mình được thấy (ví của mình).
-- Truy vấn con đọc wallets nên chịu chính sách w_visible.
CREATE POLICY t_owner_insert ON wallet.transactions
  FOR INSERT TO app_customer
  WITH CHECK (EXISTS (SELECT 1 FROM wallet.wallets w
                      WHERE w.wallet_id = transactions.wallet_id));

-- ---------- Kiểm tra (chụp làm minh chứng cho 5.1) ----------
\echo '--- Bảng bật RLS'
SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
FROM pg_class c
WHERE c.relnamespace = 'wallet'::regnamespace AND c.relkind = 'r'
ORDER BY c.relname;

\echo '--- Chính sách'
SELECT tablename, policyname, cmd, roles
FROM pg_policies WHERE schemaname = 'wallet'
ORDER BY tablename, policyname;

\echo '--- Quyền theo cột trên customers'
SELECT grantee, column_name, string_agg(privilege_type, ', ' ORDER BY privilege_type) AS quyen
FROM information_schema.column_privileges
WHERE table_schema = 'wallet' AND table_name = 'customers'
  AND grantee IN ('app_customer','app_support','app_kyc')
GROUP BY grantee, column_name
ORDER BY grantee, column_name;
