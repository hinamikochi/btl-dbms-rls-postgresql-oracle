"""
bench_rq3_oracle.py - Đo p95, chi phí ghi, dung lượng chỉ mục trên Oracle (6.1-6.3).
Quy trình làm giống bench_rq3.py của PostgreSQL để hai hệ so được với nhau:
Điều kiện giống nhau: cùng hai nhóm ví, 5 lượt, thứ tự cấu hình xoay vòng, mỗi lượt x cấu hình một phiên sp_01 mới,
Làm ấm mỗi ví 1 lần, 200 truy vấn xen kẽ, p95 theo hạng gần nhất, ghi 10.000 giao dịch (5 lần, ROLLBACK).
  py bench_rq3_oracle.py --tag ora_1m --sql-dir C:/btl/oracle/sql --out C:/btl/out
Tắt dịch vụ PostgreSQL trong lúc đo.
"""
import argparse
import csv
import os
import statistics
import time
from datetime import datetime, timezone

from ora_common import connect, run_script, canonical_md5, p95, QUERY, DEFAULT_DSN

WRITE_SQL = """
INSERT INTO transactions (transaction_id, wallet_id, occurred_at, amount, tx_type, meta)
SELECT :base + LEVEL,
       CASE WHEN MOD(LEVEL, 5) = 0 THEN 1 + MOD(TRUNC(LEVEL / 5), 20)
            ELSE 21 + MOD(LEVEL * 7919, 24980) END,
       TIMESTAMP '2026-10-28 00:00:00' + NUMTODSINTERVAL(LEVEL, 'SECOND'),
       100000, 'PAYMENT', JSON('{"channel":"app"}')
FROM dual CONNECT BY LEVEL <= :n
"""

ap = argparse.ArgumentParser()
ap.add_argument("--tag", required=True)
ap.add_argument("--dsn", default=DEFAULT_DSN)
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
cfg_file = lambda c: os.path.join(a.sql_dir, f"ora_config_{c.lower()}.sql")

own = connect("wallet", dsn=a.dsn)
with own.cursor() as cur:
    cur.execute("""SELECT w.wallet_id FROM wallets w JOIN customers c ON c.customer_id = w.customer_id
                   WHERE w.wallet_id <= 20 AND c.branch_id = 'BR01' ORDER BY w.wallet_id""")
    heavy = [r[0] for r in cur.fetchall()]
    cur.execute("""SELECT w.wallet_id FROM wallets w JOIN customers c ON c.customer_id = w.customer_id
                   WHERE w.wallet_id > 20 AND c.branch_id = 'BR01'
                     AND EXISTS (SELECT 1 FROM transactions t WHERE t.wallet_id = w.wallet_id)
                   ORDER BY w.wallet_id FETCH FIRST 20 ROWS ONLY""")
    small = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT wallet_id, COUNT(*) FROM transactions WHERE wallet_id IN (" +
                ",".join(str(x) for x in heavy + small) + ") GROUP BY wallet_id")
    counts = dict(cur.fetchall())
print("Nhóm nhiều GD:", heavy)
print("Nhóm ít GD:   ", small)
with open(os.path.join(a.out, f"wallet_groups_{a.tag}.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["db", "group", "wallet_id", "tx_count"])
    for g, lst in (("nhieu", heavy), ("it", small)):
        for wid in lst:
            w.writerow([a.tag, g, wid, counts.get(wid, 0)])

req_rows, p95_rows, result_hash = [], [], {}
for run in range(1, a.runs + 1):
    k = (run - 1) % len(configs)
    for cfg in configs[k:] + configs[:k]:
        run_script(own, cfg_file(cfg))
        with connect("sp_01", dsn=a.dsn) as conn:
            with conn.cursor() as cur:
                for wid in heavy + small:                       # làm ấm
                    cur.execute(QUERY, w=wid)
                    result_hash.setdefault((cfg, wid), canonical_md5(cur.fetchall()))
                lat = {"nhieu": [], "it": []}
                for i in range(a.per_run):
                    grp = "nhieu" if i % 2 == 0 else "it"
                    lst = heavy if grp == "nhieu" else small
                    wid = lst[(i // 2) % len(lst)]
                    t0 = time.perf_counter()
                    cur.execute(QUERY, w=wid)
                    rows = cur.fetchall()
                    ms = (time.perf_counter() - t0) * 1000
                    lat[grp].append(ms)
                    req_rows.append([a.tag, cfg, run, i + 1, grp, wid, len(rows), f"{ms:.4f}"])
        for grp, v in lat.items():
            p95_rows.append([a.tag, cfg, run, grp, len(v), f"{p95(v):.4f}", f"{statistics.median(v):.4f}"])
            print(f"lượt {run} {cfg} {grp:5s}: p95 = {p95(v):8.3f} ms  (n={len(v)})")


def dump(name, header, rows):
    with open(os.path.join(a.out, f"{name}_{a.tag}.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


dump("requests", ["db", "config", "run", "seq", "group", "wallet_id", "rows", "latency_ms"], req_rows)
dump("p95_by_run", ["db", "config", "run", "group", "n", "p95_ms", "median_ms"], p95_rows)

summary = []
for cfg in configs:
    for grp in ("nhieu", "it"):
        vals = [float(r[5]) for r in p95_rows if r[1] == cfg and r[3] == grp]
        summary.append([a.tag, cfg, grp, len(vals), f"{statistics.median(vals):.4f}",
                        f"{min(vals):.4f}", f"{max(vals):.4f}"])
dump("p95_summary", ["db", "config", "group", "runs", "median_p95_ms", "min_p95_ms", "max_p95_ms"], summary)
print("\nTrung vị p95 theo cấu hình (ms):")
for r in summary:
    print(f"  {r[1]} {r[2]:5s}: {r[4]}  [min {r[5]}, max {r[6]}]")

eq, n_diff = [], 0
for wid in heavy + small:
    hs = [result_hash[(c, wid)] for c in configs]
    same = len(set(hs)) == 1
    n_diff += 0 if same else 1
    eq.append([a.tag, wid] + hs + [same])
dump("equivalence", ["db", "wallet_id"] + [f"md5_{c}" for c in configs] + ["identical"], eq)
print(f"\nSố ví có kết quả khác nhau giữa các cấu hình: {n_diff}")

write_rows, idx_rows = [], []
with own.cursor() as cur:
    cur.execute("SELECT MAX(transaction_id) FROM transactions")
    base_id = int(cur.fetchone()[0]) + 1_000_000
for cfg in configs:
    run_script(own, cfg_file(cfg))
    with own.cursor() as cur:
        cur.execute("""SELECT i.index_name, s.bytes FROM user_indexes i
                       JOIN user_segments s ON s.segment_name = i.index_name
                       WHERE i.table_name = 'TRANSACTIONS' ORDER BY 1""")
        for name, size in cur.fetchall():
            idx_rows.append([a.tag, cfg, name, size, f"{size / 1048576:.2f}"])
    for rep in range(1, a.write_reps + 1):
        with own.cursor() as cur:
            t0 = time.perf_counter()
            cur.execute(WRITE_SQL, base=base_id, n=a.write_rows)
            ms = (time.perf_counter() - t0) * 1000
        own.rollback()
        write_rows.append([a.tag, cfg, rep, a.write_rows, f"{ms:.2f}"])
        print(f"ghi {cfg} lần {rep}: {ms:.1f} ms / {a.write_rows} dòng")
dump("write_cost", ["db", "config", "rep", "rows", "ms"], write_rows)
dump("index_bytes", ["db", "config", "index", "bytes", "MiB"], idx_rows)

run_script(own, cfg_file("C1"))
own.close()
print(f"\nXong lúc {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} UTC. CSV nằm trong {a.out}")
