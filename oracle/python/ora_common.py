"""Hàm dùng chung cho các script Oracle (cần: py -m pip install oracledb)."""
import hashlib
import math
import re

import oracledb

oracledb.defaults.fetch_decimals = True   # NUMBER -> Decimal, giữ đúng 2 chữ số lẻ

DEFAULT_DSN = "localhost:1521/FREEPDB1"
PASSWORD = "Btl2026"

QUERY = """
SELECT t.transaction_id, t.occurred_at, t.amount, c.phone_last4
FROM wallet.transactions t
JOIN wallet.wallets w              ON w.wallet_id   = t.wallet_id
JOIN wallet.v_customers_support c  ON c.customer_id = w.customer_id
WHERE t.wallet_id = :w
ORDER BY t.occurred_at DESC, t.transaction_id DESC
FETCH FIRST 20 ROWS ONLY
"""


def connect(user, password=PASSWORD, dsn=DEFAULT_DSN):
    return oracledb.connect(user=user, password=password, dsn=dsn)


def run_script(conn, path):
    """Chạy tệp .sql gồm các khối kết thúc bằng một dòng chỉ có dấu '/'."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    chunks = re.split(r"^\s*/\s*$", text, flags=re.M)
    with conn.cursor() as cur:
        for ch in chunks:
            body = "\n".join(l for l in ch.splitlines() if not l.strip().startswith("--")).strip()
            if not body:
                continue
            if not re.match(r"(?is)^(BEGIN|DECLARE|CREATE\s+OR\s+REPLACE\s+(PACKAGE|FUNCTION|PROCEDURE|TRIGGER))", body):
                body = body.rstrip(";")
            cur.execute(body)
    conn.commit()


def canonical_md5(rows):
    """Cùng định dạng với bench_rq3.py của PostgreSQL để so kết quả giữa hai hệ."""
    text = "\n".join(f"{r[0]}|{r[1]:%Y-%m-%d %H:%M:%S}|{r[2]:.2f}|{r[3]}" for r in rows)
    return hashlib.md5(text.encode()).hexdigest()


def p95(values):
    s = sorted(values)
    return s[math.ceil(0.95 * len(s)) - 1]


def err_text(e):
    return "ERROR " + str(e).splitlines()[0]
