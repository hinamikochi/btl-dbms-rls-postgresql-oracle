"""
plans_pg.py - Thu kế hoạch thực thi RQ3 trên PostgreSQL (Hình 5.3, mục 5.4.4), ĐĂNG NHẬP BẰNG sp_01.
  py plans_pg.py --db wallet_1m --admin-password <mk postgres> --sql-dir C:/btl/sql --out C:/btl/out
Với mỗi cấu hình C0, C1, C2 (postgres chỉ áp dụng cấu hình, không chạy truy vấn đo):
  - phiên sp_01 PREPARE câu truy vấn, chạy 6 lần để làm ấm (từ lần thứ 6 PostgreSQL có thể chuyển sang
    kế hoạch chung - generic plan - giống điều xảy ra trong script đo p95, vì psycopg cũng chuẩn bị câu
    lệnh sau 5 lần chạy), rồi EXPLAIN (ANALYZE, BUFFERS, VERBOSE) EXECUTE cho ví 1 và ví 20001;
  - ghi thêm kết quả trả về để so C0/C1/C2 (mục 5.5.1).
Kết thúc ở C1.
"""
import argparse
import os

import psycopg

ap = argparse.ArgumentParser()
ap.add_argument("--host", default="localhost")
ap.add_argument("--port", type=int, default=5432)
ap.add_argument("--db", required=True)
ap.add_argument("--admin-user", default="postgres")
ap.add_argument("--admin-password", default="")
ap.add_argument("--password", default="Btl@2026")
ap.add_argument("--configs", default="C0,C1,C2")
ap.add_argument("--sql-dir", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

PREP = """PREPARE latest20(bigint) AS
SELECT t.transaction_id, t.occurred_at, t.amount, c.phone_last4
FROM wallet.transactions t
JOIN wallet.wallets   w ON w.wallet_id   = t.wallet_id
JOIN wallet.customers c ON c.customer_id = w.customer_id
WHERE t.wallet_id = $1
ORDER BY t.occurred_at DESC, t.transaction_id DESC
LIMIT 20"""

base = dict(host=a.host, port=a.port, dbname=a.db)
admin = psycopg.connect(**base, user=a.admin_user, password=a.admin_password, autocommit=True)


def apply(cfg):
    with open(os.path.join(a.sql_dir, f"config_{cfg.lower()}.sql"), encoding="utf-8") as f:
        admin.execute(f.read())


for cfg in [c.strip().upper() for c in a.configs.split(",")]:
    apply(cfg)
    plan, res = [], []
    with psycopg.connect(**base, user="sp_01", password=a.password, autocommit=True) as sp:
        cur = sp.cursor()
        cur.execute("SELECT current_user, now()")
        who, ts = cur.fetchone()
        plan.append(f"### {a.db} {cfg}  phiên đăng nhập: {who}  lúc {ts:%Y-%m-%d %H:%M:%S} UTC")
        cur.execute(PREP)
        for wid in (1, 20001):
            for _ in range(6):
                cur.execute(f"EXECUTE latest20({wid})")
                rows = cur.fetchall()
            res.append(f"### vi {wid}")
            res += [f"{r[0]}|{r[1]:%Y-%m-%d %H:%M:%S}|{r[2]:.2f}|{r[3]}" for r in rows]
            cur.execute(f"EXPLAIN (ANALYZE, BUFFERS, VERBOSE) EXECUTE latest20({wid})")
            plan.append(f"\n### vi {wid} ({'nhieu' if wid == 1 else 'it'} giao dich)")
            plan += [r[0] for r in cur.fetchall()]
    with open(os.path.join(a.out, f"plan_pg_{a.db}_{cfg}.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(plan) + "\n")
    with open(os.path.join(a.out, f"result_pg_{a.db}_{cfg}.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(res) + "\n")
    print(f"{cfg}: đã ghi plan_pg_{a.db}_{cfg}.txt, result_pg_{a.db}_{cfg}.txt")

apply("C1")
admin.close()
