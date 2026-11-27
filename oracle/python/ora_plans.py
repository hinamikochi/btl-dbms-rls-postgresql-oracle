"""
ora_plans.py - Thu kế hoạch thực tế trên Oracle cho Hình 6.1 / mục 6.3.2-6.3.3.
  py ora_plans.py --tag ora_1m --system-password <mk SYSTEM> --sql-dir C:/btl/oracle/sql --out C:/btl/out
Với mỗi cấu hình C0, C1, C2:
  - WALLET áp dụng ora_config_cX.sql;
  - phiên sp_01 chạy truy vấn 20 GD mới nhất (ví 1 và ví 20001) có gợi ý gather_plan_statistics,
    kèm một nhãn riêng trong chú thích để tìm đúng SQL_ID;
  - phiên SYSTEM (có quyền xem cursor) tìm SQL_ID/CHILD_NUMBER trong V$SQL rồi in
    DBMS_XPLAN.DISPLAY_CURSOR(sql_id, child, 'ALLSTATS LAST') => có E-Rows, A-Rows, Starts, Buffers.
Kết thúc ở C1.
"""
import argparse
import os
import time

from ora_common import connect, run_script, canonical_md5, QUERY, DEFAULT_DSN

ap = argparse.ArgumentParser()
ap.add_argument("--tag", required=True)
ap.add_argument("--system-password", required=True)
ap.add_argument("--sql-dir", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--dsn", default=DEFAULT_DSN)
ap.add_argument("--configs", default="C0,C1,C2")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

own = connect("wallet", dsn=a.dsn)
sysc = connect("system", a.system_password, a.dsn)
stamp = time.strftime("%H%M%S")

for cfg in [c.strip().upper() for c in a.configs.split(",")]:
    run_script(own, os.path.join(a.sql_dir, f"ora_config_{cfg.lower()}.sql"))
    plan_lines, res_lines = [], []
    with connect("sp_01", dsn=a.dsn) as sp:
        for wid in (1, 20001):
            tag = f"RQ3_{a.tag}_{cfg}_W{wid}_{stamp}"
            sql = QUERY.replace("SELECT t.transaction_id",
                                f"SELECT /*+ gather_plan_statistics */ /* {tag} */ t.transaction_id", 1)
            with sp.cursor() as cur:
                for _ in range(3):                       # làm ấm; lần cuối là lần được in
                    cur.execute(sql, w=wid)
                    rows = cur.fetchall()
            res_lines.append(f"### {cfg} vi {wid}  md5={canonical_md5(rows)}")
            res_lines += [f"{r[0]}|{r[1]:%Y-%m-%d %H:%M:%S}|{r[2]:.2f}|{r[3]}" for r in rows]
            with sysc.cursor() as cur:
                cur.execute("""SELECT sql_id, child_number FROM v$sql
                               WHERE sql_text LIKE :p AND sql_text NOT LIKE '%v$sql%'
                                 AND parsing_schema_name = 'SP_01'
                               ORDER BY last_active_time DESC FETCH FIRST 1 ROWS ONLY""",
                            p=f"%{tag}%")
                sql_id, child = cur.fetchone()
                cur.execute("""SELECT plan_table_output FROM
                               TABLE(DBMS_XPLAN.DISPLAY_CURSOR(:s, :c, 'ALLSTATS LAST'))""",
                            s=sql_id, c=child)
                plan_lines.append(f"### {a.tag} {cfg} vi {wid}  SQL_ID={sql_id} CHILD={child}")
                plan_lines += [r[0] or "" for r in cur.fetchall()]
                plan_lines.append("")
    with open(os.path.join(a.out, f"plan_ora_{a.tag}_{cfg}.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(plan_lines))
    with open(os.path.join(a.out, f"result_ora_{a.tag}_{cfg}.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(res_lines) + "\n")
    print(f"{cfg}: đã ghi plan_ora_{a.tag}_{cfg}.txt và result_ora_{a.tag}_{cfg}.txt")
    print("\n".join(plan_lines[:40]))

run_script(own, os.path.join(a.sql_dir, "ora_config_c1.sql"))
own.close(); sysc.close()
