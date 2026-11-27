"""
tests_oracle.py - Kịch bản đối chứng 1 trên Oracle: UPDATE đưa dòng ra ngoài phạm vi
(update_check của VPD so với WITH CHECK của PostgreSQL). Mã ca trùng với tests_pg.py.
  py tests_oracle.py --tag ora_1m --out C:/btl/out
- Mọi "actual" lấy từ phiên ĐĂNG NHẬP THẬT bằng sp_01 / kyc_01 (ngữ cảnh do trigger đăng nhập đặt).
- WALLET (chủ sở hữu, vị từ NULL) chỉ dùng để tính đáp án và kiểm tra giá trị sau cùng.
- R1-08, R1-09 là điều kiện tiên quyết: xác nhận context và VPD đang hoạt động đúng phạm vi
  trước khi xét các ca UPDATE. Mọi UPDATE thử đều ROLLBACK.
Chạy ở cấu hình C1.
"""
import argparse
import csv
import os
from datetime import datetime, timezone

import oracledb
from ora_common import connect, err_text, DEFAULT_DSN

ap = argparse.ArgumentParser()
ap.add_argument("--tag", default="ora_1m")
ap.add_argument("--out", required=True)
ap.add_argument("--dsn", default=DEFAULT_DSN)
a = ap.parse_args()

own = connect("wallet", dsn=a.dsn)
users = {u: connect(u, dsn=a.dsn) for u in ("sp_01", "kyc_01")}
results = []


def run(conn, sql, mode="scalar"):
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            if mode == "rowcount":
                return str(cur.rowcount)
            row = cur.fetchone()
            return "" if row is None or row[0] is None else str(row[0])
    except oracledb.DatabaseError as e:
        return err_text(e)
    finally:
        conn.rollback()


def add(case_id, role, desc, expected, actual):
    ok = actual == expected or (expected.startswith("ERROR") and actual.startswith(expected))
    results.append([case_id, "RQ1", role, desc, expected, actual, ok,
                    datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")])


sp, kyc = users["sp_01"], users["kyc_01"]
print("Ngữ cảnh phiên sp_01 :", run(sp, "SELECT SYS_CONTEXT('WALLET_CTX','USER_NAME') || '/' || "
                                       "SYS_CONTEXT('WALLET_CTX','KIND') FROM dual"))
print("Ngữ cảnh phiên kyc_01:", run(kyc, "SELECT SYS_CONTEXT('WALLET_CTX','USER_NAME') || '/' || "
                                         "SYS_CONTEXT('WALLET_CTX','KIND') FROM dual"))

# ----- Điều kiện tiên quyết: VPD lọc đúng phạm vi đọc
add("R1-08", "sp_01", "Số hồ sơ hỗ trợ BR01 thấy được",
    run(own, "SELECT COUNT(*) FROM customers WHERE branch_id = 'BR01'"),
    run(sp, "SELECT COUNT(*) FROM wallet.v_customers_support"))
add("R1-09", "kyc_01", "Số hồ sơ KYC (ca BR01 + BR02) thấy được",
    run(own, "SELECT COUNT(*) FROM customers WHERE branch_id IN ('BR01','BR02')"),
    run(kyc, "SELECT COUNT(*) FROM wallet.v_customers_full"))

# ----- Kịch bản đối chứng 1: ba trường hợp UPDATE
add("R1-14", "kyc_01", "UPDATE hợp lệ: khách 6 BR01 -> BR02", "1",
    run(kyc, "UPDATE wallet.v_customers_full SET branch_id = 'BR02' WHERE customer_id = 6", "rowcount"))
add("R1-15", "kyc_01", "UPDATE dòng bị ẩn: khách 3 (BR03) -> BR02", "0",
    run(kyc, "UPDATE wallet.v_customers_full SET branch_id = 'BR02' WHERE customer_id = 3", "rowcount"))
add("R1-16", "kyc_01", "UPDATE đưa khách 6 sang BR03 (ngoài phạm vi) -> update_check chặn", "ERROR ORA-28115",
    run(kyc, "UPDATE wallet.v_customers_full SET branch_id = 'BR03' WHERE customer_id = 6", "rowcount"))
add("R1-17", "wallet", "Chi nhánh khách 6 sau các ca UPDATE (giá trị gốc được giữ)", "BR01",
    run(own, "SELECT branch_id FROM customers WHERE customer_id = 6"))
add("R1-18", "sp_01", "Hỗ trợ thử UPDATE branch_id (không có quyền UPDATE)", "ERROR ORA-41900",
    run(sp, "UPDATE wallet.v_customers_support SET branch_id = 'BR02' WHERE customer_id = 6", "rowcount"))

os.makedirs(a.out, exist_ok=True)
path = os.path.join(a.out, f"security_cases_ora_{a.tag}.csv")
with open(path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["case_id", "rq", "role_name", "description", "expected", "actual", "pass", "run_at"])
    w.writerows(results)
for r in results:
    print(f"{r[0]}  {'ĐẠT' if r[6] else 'LỖI'}  {r[2]:8s} {r[3]}")
    if not r[6]:
        print(f"        kỳ vọng: {r[4][:100]}\n        thực tế: {r[5][:100]}")
print(f"\nĐạt {sum(r[6] for r in results)}/{len(results)} ca. Đã ghi {path}")
for c in [own, *users.values()]:
    c.close()
