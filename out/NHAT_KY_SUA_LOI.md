# Nhật ký sửa lỗi khi chạy thực nghiệm

Máy chạy: Windows 11, PostgreSQL 18.6, Oracle AI Database 26ai Free 23.26.4.0.0 (PDB FREEPDB1).
Bộ script gốc: `btl_scripts_v3.zip`, giải nén vào `C:\btl`.
Phần A (PostgreSQL, Bước 1–8): không phải sửa script nào.

---

## Sửa 1: `oracle/sql/00_ora_users.sql`, thêm quyền `CREATE SEQUENCE` cho WALLET

- **Thời điểm:** Bước 10, ngày 27/11/2026, khi chạy `01_ora_schema.sql` lần đầu.
- **Lệnh:** `sqlplus -S wallet/Btl2026@localhost:1521/FREEPDB1 @C:/btl/oracle/sql/01_ora_schema.sql`
- **Lỗi nguyên văn:**
  ```
  CREATE TABLE shift_assignments (
  *
  ERROR at line 1:
  ORA-01031: insufficient privileges
  ...
  CREATE INDEX ix_shift_staff	 ON shift_assignments (staff_role, branch_id)
                                      *
  ERROR at line 1:
  ORA-00942: table or view "WALLET"."SHIFT_ASSIGNMENTS" does not exist
  ```
  Năm bảng còn lại và 3 chỉ mục được tạo. SQL*Plus không dừng khi gặp lỗi, nên exit code vẫn là 0.
- **Nguyên nhân:** cột `assignment_id NUMBER GENERATED ALWAYS AS IDENTITY` buộc Oracle tạo một sequence ngầm, nên chủ bảng phải có quyền `CREATE SEQUENCE`. Script chỉ cấp 7 quyền và thiếu quyền này. Đã xác nhận bằng `dba_sys_privs`: WALLET có đúng 7 quyền, không có `CREATE SEQUENCE`.
- **Sửa (dòng 29):**
  ```sql
  -- trước
  GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE PROCEDURE,
        CREATE TRIGGER, CREATE ANY CONTEXT, ADMINISTER DATABASE TRIGGER TO wallet;
  -- sau
  GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE PROCEDURE, CREATE SEQUENCE,
        CREATE TRIGGER, CREATE ANY CONTEXT, ADMINISTER DATABASE TRIGGER TO wallet;
  ```
- **Kết quả:** chạy lại `01_ora_schema.sql` tạo đủ 6 bảng và 4 chỉ mục, không có lỗi.

## Sửa 2: `oracle/sql/01_ora_schema.sql` và `oracle/sql/03_ora_security.sql`, thêm `WHENEVER SQLERROR EXIT SQL.SQLCODE`

- **Thêm vào:** dòng 1 của cả hai tệp.
- **Lý do:** mặc định SQL*Plus gặp lỗi vẫn chạy tiếp và trả exit code 0, nên một lược đồ thiếu bảng có thể bị coi là đạt (như Sửa 1). Sau khi thêm dòng này, SQL*Plus dừng ngay ở câu lệnh lỗi đầu tiên và trả exit code khác 0.
- **Đã kiểm tra trước khi thêm:** hai tệp không có câu lệnh nào được phép lỗi. `01` dùng `DROP TABLE IF EXISTS`; `03` dùng `CREATE OR REPLACE`, và vòng lặp chỉ DROP các chính sách đang tồn tại.
- **Giới hạn:** `WHENEVER SQLERROR` không bắt lỗi biên dịch của PACKAGE, FUNCTION và TRIGGER. Những lỗi này chỉ hiện dòng "created with compilation errors". Vì vậy, sau `03_ora_security.sql` phải kiểm tra thêm bằng tài khoản WALLET (xem mục Kiểm tra sau 03 bên dưới).

## Sự cố vận hành (không sửa script): chạy lại `00_ora_users.sql` khi còn phiên SP_01 đang mở

- **Lệnh:** `sqlplus -S / as sysdba` → `ALTER SESSION SET CONTAINER = FREEPDB1;` → `@C:/btl/oracle/sql/00_ora_users.sql`
- **Lỗi nguyên văn:**
  ```
  ORA-01940: cannot drop a user who is currently connected
  ORA-06512: at line 4
  ORA-01921: role name 'APP_CUSTOMER' conflicts with another user or role name
  ORA-01921: role name 'APP_SUPPORT' conflicts with another user or role name
  ORA-01921: role name 'APP_KYC' conflicts with another user or role name
  ORA-01920: user name 'SP_01' conflicts with another user or role name
  ```
- **Nguyên nhân:** cửa sổ SQL*Plus đăng nhập SP_01 (và SYSTEM), mở để chụp Hình 2.1, vẫn còn kết nối. Khối PL/SQL xóa user dừng ở SP_01, nên SP_01 và ba vai trò không bị xóa. Các lệnh `CREATE` tương ứng vì thế báo trùng tên.
- **Trạng thái sau sự cố (đã kiểm tra bằng sysdba):** WALLET, U_OWNER_A, U_OWNER_B, SP_02, KYC_01 được tạo lại ngày 27/11. SP_01 vẫn là user cũ tạo ngày 26/11, cùng mật khẩu `Btl2026`. Ba vai trò vẫn tồn tại. Cả 5 tài khoản được gán đúng vai trò. WALLET có 8 quyền, trong đó có `CREATE SEQUENCE`.
- **Cách xử lý (phương án A, nhóm chọn):** đóng hai cửa sổ SQL*Plus (SP_01, SYSTEM). Kiểm tra `v$session` không còn phiên của các tài khoản trên. Sau đó chạy lại `00_ora_users.sql` bằng sysdba, rồi `01_ora_schema.sql` bằng WALLET.
- **Kết quả:** cả hai đều có exit 0, không có dòng `ORA-` hay `SP2-`. Log ở `out/logs/step9_ora_users_clean.txt` và `out/logs/step10_ora_schema.txt`. Kiểm tra bằng phiên WALLET: đủ 6 bảng (BRANCHES, CUSTOMERS, SHIFT_ASSIGNMENTS, STAFF, TRANSACTIONS, WALLETS) và 4 chỉ mục nền (IX_CUSTOMERS_BRANCH, IX_SHIFT_STAFF, IX_TX_WALLET, IX_WALLETS_CUSTOMER). `session_privs` có `CREATE SEQUENCE`.
- **Rút kinh nghiệm:** trước khi chạy lại `00_ora_users.sql`, phải đóng mọi phiên của WALLET và các tài khoản thử.

## Sửa 3: `oracle/python/tests_oracle.py`, đổi mã lỗi kỳ vọng của ca R1-18 từ ORA-01031 sang ORA-41900

- **Thời điểm:** Bước 11, ngày 27/11/2026.
- **Lệnh:** `py tests_oracle.py --tag ora_1m --out C:/btl/out`
- **Kết quả nguyên văn (trước khi sửa):**
  ```
  R1-18  LỖI  sp_01    Hỗ trợ thử UPDATE branch_id (không có quyền UPDATE)
          kỳ vọng: ERROR ORA-01031
          thực tế: ERROR ORA-41900: missing UPDATE privilege on "WALLET"."V_CUSTOMERS_SUPPORT"
  Đạt 6/7 ca.
  ```
- **Nguyên nhân:** câu UPDATE của `sp_01` bị từ chối đúng như thiết kế, vì APP_SUPPORT không có quyền UPDATE trên V_CUSTOMERS_SUPPORT. Đây là lỗi đặc quyền, không phải lỗi chính sách. Tuy nhiên Oracle 26ai (23.26.4) báo thiếu quyền đối tượng bằng mã **ORA-41900** "missing UPDATE privilege on ...", không phải ORA-01031 "insufficient privileges" như script giả định. Hàm `add()` so khớp lỗi theo tiền tố chuỗi, nên ca này bị chấm LỖI.
- **Sửa (dòng 73):** chuỗi kỳ vọng `"ERROR ORA-01031"` được đổi thành `"ERROR ORA-41900"`. Câu lệnh thử, tài khoản và cách so khớp giữ nguyên.
- **Lần chạy đầu sau khi duyệt:** lệnh Edit chưa được áp dụng (công cụ yêu cầu đọc tệp trước), nên lần chạy lại đầu tiên vẫn dùng tệp cũ và cho 6/7 như trước. Log ở `out/logs/step11_tests_oracle_rerun.txt`, đã bị lần chạy sau ghi đè. Sau khi sửa đúng, chạy lại thì cả hai ngữ cảnh in `sp_01/SUPPORT`, `kyc_01/KYC` và đạt **7/7**.
- **Lưu ý cho báo cáo:** cột Oracle của R1-18 trong Bảng 6.1 và mục 11 của kịch bản phải ghi **ORA-41900**, không phải ORA-01031.

## Kiểm tra sau `03_ora_security.sql` (bổ sung theo yêu cầu nhóm, không sửa script)

- **Bối cảnh:** `WHENEVER SQLERROR` không bắt lỗi biên dịch PL/SQL, nên sau khi chạy `03_ora_security.sql` (exit 0) cần kiểm tra thêm bằng phiên WALLET:
  ```sql
  SELECT object_name, object_type, status FROM user_objects WHERE status <> 'VALID';
  SELECT name, type, line, text FROM user_errors;
  ```
- **Kết quả:** cả hai truy vấn đều trả `no rows selected`. Log ở `out/logs/step10_ora_compile_check.txt`.
- **Kiểm tra thêm:** `TRG_WALLET_LOGON` ở trạng thái ENABLED và VALID. WALLET_CTX_PKG (cả spec và body), 3 hàm chính sách, 2 khung nhìn đều VALID.
- **Đối chiếu md5 trước bước này:** `load_oracle.py` in `md5_transactions = df4441e5d5fc95003326a07dac5b8f57`, trùng với wallet_1m bên PostgreSQL.
