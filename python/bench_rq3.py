"""
bench_rq3.py - Đo độ trễ p95 (RQ3), chi phí ghi và dung lượng chỉ mục trên PostgreSQL.

Cài đặt (Windows, một lần):   py -m pip install "psycopg[binary]"
Chạy ví dụ:
  py bench_rq3.py --db wallet_1m --admin-password <mk_postgres> --sql-dir C:/btl/sql --out C:/btl/out

Quy trình mỗi lần chạy:
  - Lập hai nhóm ví mà sp_01 (hỗ trợ BR01, đang trong ca) được phép xem:
      nhóm "nhieu": các ví 1..20 thuộc BR01; nhóm "it": 20 ví đầu tiên từ ví 21 trở đi thuộc BR01.
  - 5 lượt; mỗi lượt chạy lần lượt các cấu hình, thứ tự xoay vòng theo lượt
    (lượt 1: C0,C1,C2; lượt 2: C1,C2,C0; ...).
  - Với mỗi lượt x cấu hình: quản trị áp dụng config_cX.sql, mở MỘT phiên mới bằng sp_01,
    làm ấm (mỗi ví 1 lần), rồi đo 200 truy vấn xen kẽ hai nhóm (100 + 100).
  - Độ trễ đo từ lúc gửi đến khi nhận đủ kết quả (execute + fetchall), phía máy khách.
  - p95 theo phương pháp hạng gần nhất: phần tử thứ ceil(0.95 * n) sau khi sắp xếp.
  - Sau phần đo đọc: đo chi phí ghi 10.000 giao dịch (5 lần, hoàn tác) và dung lượng chỉ mục.
"""

import argparse
import csv
import hashlib
import math
import os
import statistics
import time
from datetime import datetime, timezone

import psycopg

QUERY = """
SELECT t.transaction_id, t.occurred_at, t.amount, c.phone_last4
FROM wallet.transactions t
JOIN wallet.wallets   w ON w.wallet_id   = t.wallet_id
JOIN wallet.customers c ON c.customer_id = w.customer_id
WHERE t.wallet_id = %s
ORDER BY t.occurred_at DESC, t.transaction_id DESC
LIMIT 20
"""

WRITE_SQL = """
INSERT INTO wallet.transactions (transaction_id, wallet_id, occurred_at, amount, tx_type, meta)
SELECT %(base)s + i,
       CASE WHEN i %% 5 = 0 THEN 1 + (i / 5) %% 20 ELSE 21 + (i * 7919) %% 24980 END,
       timestamptz '2026-10-28 00:00:00+00' + i * interval '1 second',
       100000, 'PAYMENT', '{"channel":"app"}'::jsonb
FROM generate_series(1, %(n)s) AS i
"""


def canonical_md5(rows):
    """Băm kết quả theo định dạng chung cho cả PostgreSQL và Oracle:
    transaction_id|YYYY-MM-DD HH:MI:SS (UTC)|amount 2 số lẻ|phone_last4, mỗi dòng một bản ghi."""
    text = "\n".join(f"{r[0]}|{r[1]:%Y-%m-%d %H:%M:%S}|{r[2]:.2f}|{r[3]}" for r in rows)
    return hashlib.md5(text.encode()).hexdigest()


def p95(values):
    s = sorted(values)
    return s[math.ceil(0.95 * len(s)) - 1]


def apply_config(admin, sql_dir, cfg):
    path = os.path.join(sql_dir, f"config_{cfg.lower()}.sql")
    with open(path, encoding="utf-8") as f:
        sql = f.read()
    with admin.cursor() as cur:
        cur.execute(sql)
    admin.commit()


def pick_wallets(admin):
    with admin.cursor() as cur:
        cur.execute("""
            SELECT w.wallet_id FROM wallet.wallets w
            JOIN wallet.customers c ON c.customer_id = w.customer_id
            WHERE w.wallet_id <= 20 AND c.branch_id = 'BR01'
            ORDER BY w.wallet_id""")
        heavy = [r[0] for r in cur.fetchall()]
        cur.execute("""
            SELECT w.wallet_id FROM wallet.wallets w
            JOIN wallet.customers c ON c.customer_id = w.customer_id
            WHERE w.wallet_id > 20 AND c.branch_id = 'BR01'
              AND EXISTS (SELECT 1 FROM wallet.transactions t WHERE t.wallet_id = w.wallet_id)
            ORDER BY w.wallet_id LIMIT 20""")
        small = [r[0] for r in cur.fetchall()]
        cur.execute("""
            SELECT wallet_id, count(*) FROM wallet.transactions
            WHERE wallet_id = ANY(%s) GROUP BY wallet_id""", (heavy + small,))
        counts = dict(cur.fetchall())
    admin.commit()
    return heavy, small, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=5432)
    ap.add_argument("--db", required=True)
    ap.add_argument("--admin-user", default="postgres")
    ap.add_argument("--admin-password", default="")
    ap.add_argument("--user", default="sp_01")
    ap.add_argument("--password", default="Btl@2026")
    ap.add_argument("--configs", default="C0,C1,C2")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--per-run", type=int, default=200)
    ap.add_argument("--write-rows", type=int, default=10000)
    ap.add_argument("--write-reps", type=int, default=5)
    ap.add_argument("--sql-dir", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    configs = [c.strip().upper() for c in a.configs.split(",")]
    base = dict(host=a.host, port=a.port, dbname=a.db)
    admin = psycopg.connect(**base, user=a.admin_user, password=a.admin_password)

    heavy, small, counts = pick_wallets(admin)
    print(f"Nhóm nhiều GD: {heavy}")
    print(f"Nhóm ít GD:    {small}")
    with open(os.path.join(a.out, f"wallet_groups_{a.db}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["db", "group", "wallet_id", "tx_count"])
        for g, lst in (("nhieu", heavy), ("it", small)):
            for wid in lst:
                w.writerow([a.db, g, wid, counts.get(wid, 0)])

    req_rows, p95_rows = [], []
    result_hash = {}   # (cfg, wallet) -> md5 kết quả

    for run in range(1, a.runs + 1):
        k = (run - 1) % len(configs)
        order = configs[k:] + configs[:k]
        for cfg in order:
            apply_config(admin, a.sql_dir, cfg)
            with psycopg.connect(**base, user=a.user, password=a.password) as conn:
                conn.autocommit = True
                with conn.cursor() as cur:
                    for wid in heavy + small:          # làm ấm
                        cur.execute(QUERY, (wid,))
                        rows = cur.fetchall()
                        h = canonical_md5(rows)
                        result_hash.setdefault((cfg, wid), h)
                    lat = {"nhieu": [], "it": []}
                    for i in range(a.per_run):
                        grp = "nhieu" if i % 2 == 0 else "it"
                        lst = heavy if grp == "nhieu" else small
                        wid = lst[(i // 2) % len(lst)]
                        t0 = time.perf_counter()
                        cur.execute(QUERY, (wid,))
                        rows = cur.fetchall()
                        ms = (time.perf_counter() - t0) * 1000
                        lat[grp].append(ms)
                        req_rows.append([a.db, cfg, run, i + 1, grp, wid, len(rows), f"{ms:.4f}"])
            for grp, v in lat.items():
                p95_rows.append([a.db, cfg, run, grp, len(v), f"{p95(v):.4f}",
                                 f"{statistics.median(v):.4f}"])
                print(f"lượt {run} {cfg} {grp:5s}: p95 = {p95(v):8.3f} ms  (n={len(v)})")

    with open(os.path.join(a.out, f"requests_{a.db}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["db", "config", "run", "seq", "group", "wallet_id", "rows", "latency_ms"])
        w.writerows(req_rows)
    with open(os.path.join(a.out, f"p95_by_run_{a.db}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["db", "config", "run", "group", "n", "p95_ms", "median_ms"])
        w.writerows(p95_rows)

    # Tóm tắt: trung vị của 5 giá trị p95 theo cấu hình x nhóm
    summary = []
    for cfg in configs:
        for grp in ("nhieu", "it"):
            vals = [float(r[5]) for r in p95_rows if r[1] == cfg and r[3] == grp]
            summary.append([a.db, cfg, grp, len(vals), f"{statistics.median(vals):.4f}",
                            f"{min(vals):.4f}", f"{max(vals):.4f}"])
    with open(os.path.join(a.out, f"p95_summary_{a.db}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["db", "config", "group", "runs", "median_p95_ms", "min_p95_ms", "max_p95_ms"])
        w.writerows(summary)
    print("\nTrung vị p95 theo cấu hình (ms):")
    for r in summary:
        print(f"  {r[1]} {r[2]:5s}: {r[4]}  [min {r[5]}, max {r[6]}]")

    # Tính tương đương kết quả giữa các cấu hình (5.5.1)
    with open(os.path.join(a.out, f"equivalence_{a.db}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["db", "wallet_id"] + [f"md5_{c}" for c in configs] + ["identical"])
        n_diff = 0
        for wid in heavy + small:
            hs = [result_hash[(c, wid)] for c in configs]
            same = len(set(hs)) == 1
            n_diff += 0 if same else 1
            w.writerow([a.db, wid] + hs + [same])
    print(f"\nSố ví có kết quả khác nhau giữa các cấu hình: {n_diff}")

    # Chi phí ghi và dung lượng chỉ mục (5.5.2)
    write_rows, idx_rows = [], []
    with admin.cursor() as cur:
        cur.execute("SELECT max(transaction_id) FROM wallet.transactions")
        base_id = cur.fetchone()[0] + 1_000_000
    admin.commit()
    for cfg in configs:
        apply_config(admin, a.sql_dir, cfg)
        with admin.cursor() as cur:
            cur.execute("""SELECT indexrelid::regclass::text, pg_relation_size(indexrelid)
                           FROM pg_index WHERE indrelid = 'wallet.transactions'::regclass
                           ORDER BY 1""")
            for name, size in cur.fetchall():
                idx_rows.append([a.db, cfg, name, size, f"{size / 1048576:.2f}"])
        admin.commit()
        for rep in range(1, a.write_reps + 1):
            with admin.cursor() as cur:
                t0 = time.perf_counter()
                cur.execute(WRITE_SQL, {"base": base_id, "n": a.write_rows})
                ms = (time.perf_counter() - t0) * 1000
            admin.rollback()
            write_rows.append([a.db, cfg, rep, a.write_rows, f"{ms:.2f}"])
            print(f"ghi {cfg} lần {rep}: {ms:.1f} ms / {a.write_rows} dòng")
    with open(os.path.join(a.out, f"write_cost_{a.db}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["db", "config", "rep", "rows", "ms"])
        w.writerows(write_rows)
    with open(os.path.join(a.out, f"index_bytes_{a.db}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["db", "config", "index", "bytes", "MiB"])
        w.writerows(idx_rows)

    apply_config(admin, a.sql_dir, "C1")   # trả về trạng thái C1
    admin.close()
    print(f"\nXong lúc {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC. CSV nằm trong {a.out}")


if __name__ == "__main__":
    main()
