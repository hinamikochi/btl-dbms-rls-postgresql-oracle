"""
make_chart_5_1.py - Vẽ Biểu đồ 5.1 (p95 theo cấu hình, tách theo quy mô và nhóm ví).
Cài đặt: py -m pip install matplotlib
Chạy:    py make_chart_5_1.py --out C:/btl/out
Đọc mọi tệp p95_by_run_*.csv trong thư mục --out; mỗi chấm là p95 của một lượt,
gạch ngang là trung vị của 5 lượt.
"""
import argparse
import csv
import glob
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
a = ap.parse_args()

rows = []
for path in sorted(glob.glob(os.path.join(a.out, "p95_by_run_*.csv"))):
    with open(path, encoding="utf-8") as f:
        rows += list(csv.DictReader(f))

dbs = sorted({r["db"] for r in rows}, key=lambda d: ("1m" in d, d))
groups = [("nhieu", "Ví nhiều giao dịch"), ("it", "Ví ít giao dịch")]
configs = ["C0", "C1", "C2"]

fig, axes = plt.subplots(len(groups), len(dbs), figsize=(4.2 * len(dbs), 6.4), squeeze=False)
for j, db in enumerate(dbs):
    for i, (g, gname) in enumerate(groups):
        ax = axes[i][j]
        for x, cfg in enumerate(configs):
            v = [float(r["p95_ms"]) for r in rows if r["db"] == db and r["group"] == g and r["config"] == cfg]
            if not v:
                continue
            ax.scatter([x] * len(v), v, s=18, color="#4a6fa5", alpha=0.7, zorder=3)
            m = statistics.median(v)
            ax.hlines(m, x - 0.25, x + 0.25, color="#1f2d3d", linewidth=2, zorder=4)
            ax.annotate(f"{m:.2f}", (x + 0.28, m), va="center", fontsize=8)
        ax.set_xticks(range(len(configs)), configs)
        ax.set_xlim(-0.5, len(configs) - 0.3)
        ax.set_ylim(bottom=0)
        ax.set_title(f"{db} - {gname}", fontsize=10)
        ax.set_ylabel("p95 (ms)")
        ax.grid(axis="y", color="#dddddd", zorder=0)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)

fig.tight_layout()
dst = os.path.join(a.out, "bieu_do_5_1_p95_postgresql.png")
fig.savefig(dst, dpi=200)
print("Đã lưu", dst)
