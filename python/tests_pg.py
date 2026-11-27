"""
tests_pg.py - Ca thử RQ1 (chính) và RQ2 (phụ) trên PostgreSQL, chạy bằng TÀI KHOẢN ĐĂNG NHẬP THẬT.
  py tests_pg.py --db wallet_1m --admin-password <mk postgres> --out C:/btl/out

Nguyên tắc (theo nhận xét của giảng viên):
  - Cột "actual" luôn lấy từ một phiên ĐĂNG NHẬP bằng u_owner_a, sp_01 hoặc kyc_01. Các tài khoản này
    không phải superuser, không sở hữu bảng, nên không thể bỏ qua RLS.
  - Tài khoản postgres chỉ dùng để: (a) tính đáp án kỳ vọng bằng điều kiện viết tay, (b) đổi ca / số
    điện thoại rồi khôi phục, (c) một ca ĐỐI CHỨNG (R1-22) cho thấy superuser bỏ qua RLS, nên không được
    dùng để kết luận.
  - Có cả SELECT, JOIN, UPDATE, INSERT; mọi thay đổi của tài khoản thử đều ROLLBACK.
  - Biên ca: quản trị đổi ca và COMMIT, phiên thử truy vấn ngay sau đó (cùng cách làm với Oracle).
Chạy ở cấu hình C1 hoặc C2.
"""
import argparse
import csv
import hashlib
import os
from datetime import datetime, timezone

import psycopg

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="localhost")
ap.add_argument("--port", type=int, default=5432)
ap.add_argument("--db", required=True)
ap.add_argument("--admin-user", default="postgres")
ap.add_argument("--admin-password", default="")
ap.add_argument("--password", default="Btl@2026", help="mật khẩu chung của các tài khoản thử")
ap.add_argument("--out", required=True)
a = ap.parse_args()

base = dict(host=a.host, port=a.port, dbname=a.db)
admin = psycopg.connect(**base, user=a.admin_user, password=a.admin_password)
users = {u: psycopg.connect(**base, user=u, password=a.password)
         for u in ("u_owner_a", "sp_01", "kyc_01")}
results = []


def _q(conn, sql, params, mode):
    """Chạy một câu, trả về chữ; luôn ROLLBACK để không để lại thay đổi và để now() mới ở câu sau."""
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if mode == "rowcount":
                return str(cur.rowcount)
            rows = cur.fetchall()
            if mode == "scalar":
                return "" if not rows or rows[0][0] is None else str(rows[0][0])
            ids = ",".join(str(r[0]) for r in rows)
            if mode == "count_md5":
                return f"{len(rows)}:{hashlib.md5(ids.encode()).hexdigest()}"
            return ids
    except psycopg.Error as e:
        return f"ERROR {e.sqlstate}: {str(e).splitlines()[0]}"
    finally:
        conn.rollback()


def run(user, sql, params=None, mode="scalar"):
    return _q(users[user], sql, params, mode)


def adm(sql, params=None, mode="scalar"):
    return _q(admin, sql, params, mode)


def adm_commit(sql, params=None):
    with admin.cursor() as cur:
        cur.execute(sql, params)
    admin.commit()


def add(case_id, rq, role, desc, expected, actual):
    ok = actual == expected or (expected.startswith("ERROR") and actual.startswith(expected))
    results.append([case_id, rq, role, desc, expected, actual, ok,
                    datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")])


LATEST20 = """
SELECT t.transaction_id
FROM wallet.transactions t
JOIN wallet.wallets   w ON w.wallet_id   = t.wallet_id
JOIN wallet.customers c ON c.customer_id = w.customer_id
WHERE t.wallet_id = %s {extra}
ORDER BY t.occurred_at DESC, t.transaction_id DESC
LIMIT 20"""
NEW_TX = """INSERT INTO wallet.transactions (transaction_id, wallet_id, occurred_at, amount, tx_type)
            VALUES (%s, %s, now(), 50000, 'PAYMENT')"""
new_id = int(adm("SELECT max(transaction_id) + 1000000 FROM wallet.transactions"))

# ===================== RQ1: phạm vi dòng (trục chính) =====================
add("R1-01", "RQ1", "u_owner_a", "Chủ ví đọc toàn bộ customers",
    adm("SELECT customer_id FROM wallet.customers WHERE owner_role = 'u_owner_a' ORDER BY 1", mode="list"),
    run("u_owner_a", "SELECT customer_id FROM wallet.customers ORDER BY 1", mode="list"))

add("R1-02", "RQ1", "u_owner_a", "Chủ ví đọc hồ sơ khách 6 của người khác (cùng chi nhánh)", "",
    run("u_owner_a", "SELECT customer_id FROM wallet.customers WHERE customer_id = 6", mode="list"))

J3 = """SELECT t.transaction_id FROM wallet.transactions t
        JOIN wallet.wallets w ON w.wallet_id = t.wallet_id
        JOIN wallet.customers c ON c.customer_id = w.customer_id {where} ORDER BY t.transaction_id"""
add("R1-03", "RQ1", "u_owner_a", "Chủ ví JOIN customers-wallets-transactions (số dòng:md5 tập mã)",
    adm(J3.format(where="WHERE c.owner_role = 'u_owner_a'"), mode="count_md5"),
    run("u_owner_a", J3.format(where=""), mode="count_md5"))

add("R1-04", "RQ1", "sp_01", "Hỗ trợ BR01 trong ca, JOIN 3 bảng, 20 GD mới nhất ví 20001",
    adm(LATEST20.format(extra="AND c.branch_id = 'BR01'"), (20001,), mode="list"),
    run("sp_01", LATEST20.format(extra=""), (20001,), mode="list"))

add("R1-05", "RQ1", "sp_01", "Hỗ trợ BR01, 20 GD mới nhất ví 1 (có thời điểm trùng ở ranh giới)",
    adm(LATEST20.format(extra="AND c.branch_id = 'BR01'"), (1,), mode="list"),
    run("sp_01", LATEST20.format(extra=""), (1,), mode="list"))

add("R1-06", "RQ1", "sp_01", "Hỗ trợ BR01 JOIN 3 bảng trên ví 3 của khách BR03 (sai chi nhánh)", "0",
    run("sp_01", """SELECT count(*) FROM wallet.transactions t
                    JOIN wallet.wallets w ON w.wallet_id = t.wallet_id
                    JOIN wallet.customers c ON c.customer_id = w.customer_id
                    WHERE t.wallet_id = 3"""))

add("R1-07", "RQ1", "sp_01", "Hỗ trợ BR01 đếm GD ví 3 chỉ từ transactions, không JOIN", "0",
    run("sp_01", "SELECT count(*) FROM wallet.transactions WHERE wallet_id = 3"))

br01 = adm("SELECT count(*) FROM wallet.customers WHERE branch_id = 'BR01'")
add("R1-08", "RQ1", "sp_01", "Số hồ sơ hỗ trợ BR01 thấy được", br01,
    run("sp_01", "SELECT count(*) FROM wallet.customers"))

add("R1-09", "RQ1", "kyc_01", "Số hồ sơ KYC (ca BR01 + BR02) thấy được",
    adm("SELECT count(*) FROM wallet.customers WHERE branch_id IN ('BR01','BR02')"),
    run("kyc_01", "SELECT count(*) FROM wallet.customers"))

# ----- Biên ca [đầu, cuối): quản trị đổi ca + COMMIT, phiên sp_01 truy vấn, rồi khôi phục
with admin.cursor() as cur:
    cur.execute("SELECT shift_start, shift_end FROM wallet.shift_assignments WHERE staff_role = 'sp_01'")
    orig = cur.fetchone()
admin.rollback()


def with_shift(set_clause):
    adm_commit(f"UPDATE wallet.shift_assignments SET {set_clause} WHERE staff_role = 'sp_01'")
    try:
        return run("sp_01", "SELECT count(*) FROM wallet.customers")
    finally:
        adm_commit("UPDATE wallet.shift_assignments SET shift_start = %s, shift_end = %s "
                   "WHERE staff_role = 'sp_01'", orig)


add("R1-10", "RQ1", "sp_01", "Truy cập ngay sau thời điểm đầu ca", br01, with_shift("shift_start = now()"))
add("R1-11", "RQ1", "sp_01", "Truy cập trước đầu ca 10 giây", "0",
    with_shift("shift_start = now() + interval '10 seconds'"))
add("R1-12", "RQ1", "sp_01", "Truy cập 10 giây trước cuối ca", br01,
    with_shift("shift_end = now() + interval '10 seconds'"))
add("R1-13", "RQ1", "sp_01", "Truy cập ngay sau thời điểm cuối ca", "0", with_shift("shift_end = now()"))

# ----- UPDATE (kịch bản đối chứng 1 với Oracle: R1-14 -> R1-17)
add("R1-14", "RQ1", "kyc_01", "UPDATE hợp lệ: khách 6 BR01 -> BR02", "1",
    run("kyc_01", "UPDATE wallet.customers SET branch_id = 'BR02' WHERE customer_id = 6", mode="rowcount"))
add("R1-15", "RQ1", "kyc_01", "UPDATE dòng bị ẩn: khách 3 (BR03) -> BR02", "0",
    run("kyc_01", "UPDATE wallet.customers SET branch_id = 'BR02' WHERE customer_id = 3", mode="rowcount"))
add("R1-16", "RQ1", "kyc_01", "UPDATE đưa khách 6 sang BR03 (ngoài phạm vi) -> WITH CHECK chặn", "ERROR 42501",
    run("kyc_01", "UPDATE wallet.customers SET branch_id = 'BR03' WHERE customer_id = 6", mode="rowcount"))
add("R1-17", "RQ1", "postgres", "Chi nhánh khách 6 sau các ca UPDATE (giá trị gốc được giữ)", "BR01",
    adm("SELECT branch_id FROM wallet.customers WHERE customer_id = 6"))
add("R1-18", "RQ1", "sp_01", "Hỗ trợ thử UPDATE branch_id (không có quyền UPDATE)", "ERROR 42501",
    run("sp_01", "UPDATE wallet.customers SET branch_id = 'BR02' WHERE customer_id = 6", mode="rowcount"))

# ----- INSERT
add("R1-19", "RQ1", "u_owner_a", "Chủ ví tạo giao dịch trên ví 20001 của mình", "1",
    run("u_owner_a", NEW_TX, (new_id, 20001), mode="rowcount"))
add("R1-20", "RQ1", "u_owner_a", "Chủ ví tạo giao dịch trên ví 6 của người khác -> WITH CHECK chặn", "ERROR 42501",
    run("u_owner_a", NEW_TX, (new_id, 6), mode="rowcount"))
add("R1-21", "RQ1", "sp_01", "Hỗ trợ thử tạo giao dịch (không có quyền INSERT)", "ERROR 42501",
    run("sp_01", NEW_TX, (new_id, 20001), mode="rowcount"))

# ----- Đối chứng: superuser bỏ qua RLS -> không dùng để kết luận
add("R1-22", "RQ1", "postgres", "ĐỐI CHỨNG: superuser đếm GD ví 3 (bỏ qua RLS, khác R1-07)",
    adm("SELECT count(*) FROM wallet.transactions t JOIN wallet.wallets w ON w.wallet_id = t.wallet_id "
        "WHERE w.customer_id = 3 AND t.wallet_id = 3"),
    adm("SELECT count(*) FROM wallet.transactions WHERE wallet_id = 3"))

# ===================== RQ2: số điện thoại (phụ) =====================
phone, last4 = adm("SELECT phone || ',' || phone_last4 FROM wallet.customers WHERE customer_id = 1").split(",")

add("R2-01", "RQ2", "sp_01", "Hỗ trợ đọc phone_last4 khách 1", last4,
    run("sp_01", "SELECT phone_last4 FROM wallet.customers WHERE customer_id = 1"))
add("R2-02", "RQ2", "sp_01", "Hỗ trợ đọc cột phone khách 1", "ERROR 42501",
    run("sp_01", "SELECT phone FROM wallet.customers WHERE customer_id = 1"))
add("R2-03", "RQ2", "u_owner_a", "Chủ ví đọc phone của mình", phone,
    run("u_owner_a", "SELECT phone FROM wallet.customers WHERE customer_id = 1"))

adm_commit("UPDATE wallet.customers SET phone = '099999' || right(phone, 4) WHERE customer_id = 1")
try:
    a_sp = run("sp_01", "SELECT phone_last4 FROM wallet.customers WHERE customer_id = 1")
    a_owner = run("u_owner_a", "SELECT phone FROM wallet.customers WHERE customer_id = 1")
finally:
    adm_commit("UPDATE wallet.customers SET phone = %s WHERE customer_id = 1", (phone,))
add("R2-04", "RQ2", "sp_01", "Sau khi đổi 6 số đầu: hỗ trợ vẫn thấy cùng 4 số cuối", last4, a_sp)
add("R2-05", "RQ2", "u_owner_a", "Sau khi đổi 6 số đầu: chủ ví thấy số mới", "099999" + last4, a_owner)

# ===================== Kết quả =====================
os.makedirs(a.out, exist_ok=True)
path = os.path.join(a.out, f"security_cases_pg_{a.db}.csv")
with open(path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["case_id", "rq", "role_name", "description", "expected", "actual", "pass", "run_at"])
    w.writerows(results)
for r in results:
    print(f"{r[0]}  {'ĐẠT' if r[6] else 'LỖI'}  {r[2]:10s} {r[3]}")
    if not r[6]:
        print(f"        kỳ vọng: {r[4][:100]}\n        thực tế: {r[5][:100]}")
print(f"\nĐạt {sum(r[6] for r in results)}/{len(results)} ca. Đã ghi {path}")
for c in [admin, *users.values()]:
    c.close()
