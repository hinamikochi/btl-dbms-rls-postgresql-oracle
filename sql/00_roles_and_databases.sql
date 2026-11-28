-- =====================================================================
-- 00_roles_and_databases.sql
-- Tạo vai trò (dùng chung cho cả cụm) và hai CSDL thực nghiệm.
-- =====================================================================

-- Nhóm vai trò (không đăng nhập): mỗi nhóm ứng với một loại người dùng
-- 3 vai trò nhóm: app_customer, app_support, app_kyc
-- 5 account: u_owner_a, u_owner_b, sp_01, sp_02, kyc_01
-- 2 CSDL: wallet_100k, wallet_1m
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_customer') THEN
    CREATE ROLE app_customer NOLOGIN;            -- chủ ví
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_support') THEN
    CREATE ROLE app_support NOLOGIN;             -- nhân viên hỗ trợ
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_kyc') THEN
    CREATE ROLE app_kyc NOLOGIN;                 -- nhân viên xác minh danh tính
  END IF;
END $$;

-- Tài khoản đăng nhập dùng trong thực nghiệm, mật khẩu: Btl@2026
DO $$
DECLARE
  r record;
BEGIN
  FOR r IN SELECT * FROM (VALUES
      ('u_owner_a', 'app_customer'),
      ('u_owner_b', 'app_customer'),
      ('sp_01',     'app_support'),
      ('sp_02',     'app_support'),
      ('kyc_01',    'app_kyc')) AS t(login, grp)
  LOOP
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r.login) THEN
      EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L IN ROLE %I',
                     r.login, 'Btl@2026', r.grp);
    END IF;
  END LOOP;
END $$;

-- Tạo hai CSDL cho hai quy mô dữ liệu. CREATE DATABASE không chạy được trong DO,
-- nếu CSDL đã tồn tại thì bỏ qua lỗi "already exists".
CREATE DATABASE wallet_100k;
CREATE DATABASE wallet_1m;

-- Mọi phiên trong hai CSDL hiển thị và so sánh thời gian theo UTC
ALTER DATABASE wallet_100k SET timezone = 'UTC';
ALTER DATABASE wallet_1m   SET timezone = 'UTC';

-- Check
SELECT r.rolname, r.rolcanlogin,
       array_agg(g.rolname) FILTER (WHERE g.rolname IS NOT NULL) AS member_of
FROM pg_roles r
LEFT JOIN pg_auth_members m ON m.member = r.oid
LEFT JOIN pg_roles g        ON g.oid = m.roleid
WHERE r.rolname IN ('app_customer','app_support','app_kyc',
                    'u_owner_a','u_owner_b','sp_01','sp_02','kyc_01')
GROUP BY r.rolname, r.rolcanlogin
ORDER BY r.rolname;
