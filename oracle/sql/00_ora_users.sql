-- =====================================================================
-- 00_ora_users.sql
-- Chạy MỘT LẦN bằng SYS trong PDB FREEPDB1. Trên Windows, mở Command Prompt:
--   sqlplus / as sysdba
--   SQL> ALTER SESSION SET CONTAINER = FREEPDB1;
--   SQL> @C:/btl/oracle/sql/00_ora_users.sql
-- Tạo chủ sở hữu dữ liệu WALLET, ba vai trò và năm tài khoản thử
-- (cùng tên với bên PostgreSQL). Mật khẩu chung: Btl2026
-- =====================================================================

SHOW CON_NAME

-- Xóa nếu chạy lại (bỏ qua lỗi "không tồn tại")
BEGIN
  FOR u IN (SELECT username FROM dba_users
            WHERE username IN ('WALLET','U_OWNER_A','U_OWNER_B','SP_01','SP_02','KYC_01')) LOOP
    EXECUTE IMMEDIATE 'DROP USER ' || u.username || ' CASCADE';
  END LOOP;
  FOR r IN (SELECT role FROM dba_roles
            WHERE role IN ('APP_CUSTOMER','APP_SUPPORT','APP_KYC')) LOOP
    EXECUTE IMMEDIATE 'DROP ROLE ' || r.role;
  END LOOP;
END;
/

-- Chủ sở hữu lược đồ, gói tin cậy và hàm chính sách
CREATE USER wallet IDENTIFIED BY Btl2026
  DEFAULT TABLESPACE users QUOTA UNLIMITED ON users;
GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE PROCEDURE, CREATE SEQUENCE,
      CREATE TRIGGER, CREATE ANY CONTEXT, ADMINISTER DATABASE TRIGGER TO wallet;
GRANT EXECUTE ON sys.dbms_rls     TO wallet;
GRANT EXECUTE ON sys.dbms_session TO wallet;

-- Ba vai trò ứng với ba loại người dùng
CREATE ROLE app_customer;
CREATE ROLE app_support;
CREATE ROLE app_kyc;

-- Năm tài khoản thử
CREATE USER u_owner_a IDENTIFIED BY Btl2026;
CREATE USER u_owner_b IDENTIFIED BY Btl2026;
CREATE USER sp_01     IDENTIFIED BY Btl2026;
CREATE USER sp_02     IDENTIFIED BY Btl2026;
CREATE USER kyc_01    IDENTIFIED BY Btl2026;

GRANT CREATE SESSION TO u_owner_a, u_owner_b, sp_01, sp_02, kyc_01;
GRANT app_customer TO u_owner_a, u_owner_b;
GRANT app_support  TO sp_01, sp_02;
GRANT app_kyc      TO kyc_01;

-- Kiểm tra (chụp làm minh chứng cho 6.1)
SELECT grantee, granted_role
FROM dba_role_privs
WHERE grantee IN ('U_OWNER_A','U_OWNER_B','SP_01','SP_02','KYC_01')
ORDER BY grantee;
