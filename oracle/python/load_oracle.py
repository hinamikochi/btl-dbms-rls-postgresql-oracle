"""
load_oracle.py - Nạp bộ CSV xuất từ PostgreSQL (06_export_csv.sql) vào Oracle FREEPDB1.
Chạy bằng tài khoản WALLET, ngay sau 01_ora_schema.sql:
  py load_oracle.py --src wallet_1m --csv-dir C:/btl/out
Cuối cùng in số dòng và md5 tập giao dịch theo ĐÚNG định dạng của 02_load_data.sql,
để so với md5 bên PostgreSQL (phải trùng nhau).
"""
import argparse
import csv
import hashlib
import os
import time
from datetime import datetime
from decimal import Decimal

from ora_common import connect, DEFAULT_DSN

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True, help="tên CSDL PostgreSQL đã xuất, vd wallet_1m")
ap.add_argument("--csv-dir", required=True)
ap.add_argument("--dsn", default=DEFAULT_DSN)
ap.add_argument("--batch", type=int, default=20000)
a = ap.parse_args()


def rows_of(name):
    path = os.path.join(a.csv_dir, f"export_{a.src}_{name}.csv")
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            yield row


def ts(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")


def load(cur, sql, gen, label):
    t0, n, buf = time.perf_counter(), 0, []
    for row in gen:
        buf.append(row)
        if len(buf) >= a.batch:
            cur.executemany(sql, buf); n += len(buf); buf = []
    if buf:
        cur.executemany(sql, buf); n += len(buf)
    print(f"  {label:13s}: {n:>9,} dòng  ({time.perf_counter() - t0:.1f} s)")


conn = connect("wallet", dsn=a.dsn)
cur = conn.cursor()
print(f"Nạp từ export_{a.src}_*.csv")

load(cur, "INSERT INTO branches VALUES (:1, :2)",
     (tuple(r) for r in rows_of("branches")), "branches")
load(cur, "INSERT INTO customers VALUES (:1, :2, :3, :4, :5, :6)",
     ((int(r[0]), r[1], r[2], r[3] or None, r[4], ts(r[5])) for r in rows_of("customers")), "customers")
load(cur, "INSERT INTO wallets VALUES (:1, :2, :3, :4)",
     ((int(r[0]), int(r[1]), r[2], ts(r[3])) for r in rows_of("wallets")), "wallets")
load(cur, "INSERT INTO transactions VALUES (:1, :2, :3, :4, :5, JSON(:6))",
     ((int(r[0]), int(r[1]), ts(r[2]), Decimal(r[3]), r[4], r[5]) for r in rows_of("transactions")),
     "transactions")
load(cur, "INSERT INTO staff VALUES (:1, :2, :3)",
     (tuple(r) for r in rows_of("staff")), "staff")

# Ca làm việc: cùng quy tắc với PostgreSQL (1 ngày trước -> 30 ngày sau, giờ UTC)
cur.execute("""
  INSERT INTO shift_assignments (staff_role, branch_id, shift_start, shift_end)
  SELECT s, b, SYS_EXTRACT_UTC(SYSTIMESTAMP) - INTERVAL '1' DAY,
               SYS_EXTRACT_UTC(SYSTIMESTAMP) + INTERVAL '30' DAY
  FROM (SELECT 'sp_01' s, 'BR01' b FROM dual UNION ALL
        SELECT 'sp_02', 'BR02' FROM dual UNION ALL
        SELECT 'kyc_01', 'BR01' FROM dual UNION ALL
        SELECT 'kyc_01', 'BR02' FROM dual)""")
conn.commit()

print("Thu thập thống kê ...")
cur.execute("BEGIN DBMS_STATS.GATHER_SCHEMA_STATS('WALLET'); END;")

print("\n--- Số dòng từng bảng")
for t in ("BRANCHES", "CUSTOMERS", "WALLETS", "TRANSACTIONS", "STAFF", "SHIFT_ASSIGNMENTS"):
    cur.execute(f"SELECT COUNT(*) FROM {t}")
    print(f"  {t.lower():18s} {cur.fetchone()[0]:>9,}")

print("\n--- md5 tập giao dịch (so với md5_transactions của PostgreSQL)")
cur.arraysize = 10000
cur.execute("""SELECT transaction_id || '|' || wallet_id || '|' ||
                      TO_CHAR(occurred_at, 'YYYY-MM-DD HH24:MI:SS') || '|' ||
                      TO_CHAR(amount, 'FM9999999999999990.00')
               FROM transactions ORDER BY transaction_id""")
h, first = hashlib.md5(), True
for (line,) in cur:
    if not first:
        h.update(b"\n")
    h.update(line.encode())
    first = False
print("  md5_transactions =", h.hexdigest())
conn.close()
