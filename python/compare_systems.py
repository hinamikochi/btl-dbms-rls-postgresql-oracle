"""
compare_systems.py - Gộp kết quả PostgreSQL và Oracle cho Chương 6.
  py compare_systems.py --out C:/btl/out
Phạm vi Oracle theo nhận xét của giảng viên: 2 kịch bản đối chứng, quy mô 1M.
Đầu vào (trong --out):
  PostgreSQL: security_cases_pg_wallet_1m.csv, p95_summary_wallet_1m.csv, equivalence_wallet_1m.csv
  Oracle:     security_cases_ora_ora_1m.csv,   p95_summary_ora_1m.csv,    equivalence_ora_1m.csv
Đầu ra:
  bang_6_1_<quy mô>.csv            kịch bản 1: các ca UPDATE của hai hệ cạnh nhau (Bảng 6.1)
  cross_equivalence_<quy mô>.csv   kết quả RQ3 của từng ví ở C1: hai hệ có trả về y hệt nhau không
  derived_p95.csv                  % thay đổi p95 C0->C1 và C1->C2 trong từng hệ
  bieu_do_6_1_p95_change.png       Biểu đồ 6.1
"""
import argparse
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
a = ap.parse_args()
SCALES = [("100k", "wallet_100k", "ora_100k"), ("1m", "wallet_1m", "ora_1m")]


def read(name):
    p = os.path.join(a.out, name)
    if not os.path.exists(p):
        print("  (thiếu)", name)
        return None
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(name, header, rows):
    with open(os.path.join(a.out, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    print("Đã ghi", name)


derived = []
for scale, pg, ora in SCALES:
    # ---- Bảng 6.1: ca thử phân quyền
    if not os.path.exists(os.path.join(a.out, f"security_cases_ora_{ora}.csv")):
        continue                          # Oracle chỉ chạy ở quy mô 1M
    sp, so = read(f"security_cases_pg_{pg}.csv"), read(f"security_cases_ora_{ora}.csv")
    if sp and so:
        pm = {r["case_id"]: r for r in sp}
        rows = []
        for o in so:                      # chỉ các ca có ở Oracle
            r = pm.get(o["case_id"], {"case_id": o["case_id"], "description": o["description"],
                                      "actual": "", "pass": ""})
            rows.append([r["case_id"], r["description"],
                         r["actual"][:60], "ĐẠT" if r["pass"] in ("t", "True") else "LỖI",
                         o.get("actual", "")[:60], "ĐẠT" if o.get("pass") in ("t", "True") else "LỖI"])
        write(f"bang_6_1_{scale}.csv",
              ["case_id", "noi_dung", "postgresql_ket_qua", "postgresql", "oracle_ket_qua", "oracle"], rows)

    # ---- Kết quả RQ3 giống nhau giữa hai hệ?
    ep, eo = read(f"equivalence_{pg}.csv"), read(f"equivalence_{ora}.csv")
    if ep and eo:
        om = {r["wallet_id"]: r for r in eo}
        rows = [[r["wallet_id"], r["md5_C1"], om.get(r["wallet_id"], {}).get("md5_C1", ""),
                 r["md5_C1"] == om.get(r["wallet_id"], {}).get("md5_C1")] for r in ep]
        write(f"cross_equivalence_{scale}.csv", ["wallet_id", "md5_pg_C1", "md5_ora_C1", "identical"], rows)
        print(f"  {scale}: {sum(r[3] for r in rows)}/{len(rows)} ví trả về kết quả giống hệt giữa hai hệ")

    # ---- % thay đổi p95 trong từng hệ
    if not os.path.exists(os.path.join(a.out, f"p95_summary_{ora}.csv")):
        continue                          # chỉ so % thay đổi ở quy mô có cả hai hệ
    for system, db in (("PostgreSQL", pg), ("Oracle", ora)):
        s = read(f"p95_summary_{db}.csv")
        if not s:
            continue
        med = {(r["config"], r["group"]): float(r["median_p95_ms"]) for r in s}
        for grp in ("nhieu", "it"):
            for f, t in (("C0", "C1"), ("C1", "C2")):
                if (f, grp) in med and (t, grp) in med:
                    pct = (med[(t, grp)] - med[(f, grp)]) / med[(f, grp)] * 100
                    derived.append([system, scale, grp, f"{f}->{t}",
                                    f"{med[(f, grp)]:.4f}", f"{med[(t, grp)]:.4f}", f"{pct:.1f}"])

write("derived_p95.csv", ["system", "scale", "group", "transition", "from_ms", "to_ms", "pct_change"], derived)

# ---- Biểu đồ 6.1
if derived:
    groups = [("nhieu", "Ví nhiều giao dịch"), ("it", "Ví ít giao dịch")]
    scales = [s for s, _, _ in SCALES if any(d[1] == s for d in derived)]
    fig, axes = plt.subplots(len(groups), len(scales), figsize=(4.6 * len(scales), 6.6), squeeze=False)
    colors = {"PostgreSQL": "#4a6fa5", "Oracle": "#c0504d"}
    for j, sc in enumerate(scales):
        for i, (g, gname) in enumerate(groups):
            ax = axes[i][j]
            for k, system in enumerate(("PostgreSQL", "Oracle")):
                for x, tr in enumerate(("C0->C1", "C1->C2")):
                    v = [float(d[6]) for d in derived if d[0] == system and d[1] == sc and d[2] == g and d[3] == tr]
                    if v:
                        xpos = x + (k - 0.5) * 0.36
                        ax.bar(xpos, v[0], width=0.34, color=colors[system],
                               label=system if x == 0 else None, zorder=3)
                        ax.annotate(f"{v[0]:+.0f}%", (xpos, v[0]), ha="center",
                                    va="bottom" if v[0] >= 0 else "top", fontsize=8)
            ax.axhline(0, color="#333333", linewidth=0.8)
            ax.set_xticks([0, 1], ["C0 → C1", "C1 → C2"])
            ax.set_title(f"{sc} - {gname}", fontsize=10)
            ax.set_ylabel("% thay đổi p95")
            ax.grid(axis="y", color="#dddddd", zorder=0)
            for sp_ in ("top", "right"):
                ax.spines[sp_].set_visible(False)
            if i == 0 and j == 0:
                ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "bieu_do_6_1_p95_change.png"), dpi=200)
    print("Đã lưu bieu_do_6_1_p95_change.png")
