"""Thực nghiệm cho báo cáo: splay tree và BST thường trên cùng dãy thao tác.

Chạy: make experiment  → report/tables/results.md, report/figures/*.png
Chi phí một thao tác = số nút duyệt trên đường tìm (độc lập với ngôn ngữ và máy).
"""

from __future__ import annotations

import math
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from splayviz.scenarios import make_ops
from splayviz.tree import SplayTree

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "report")
SIZES = [31, 255, 1023]
SCENARIOS = ["sequential", "working_set", "zipf", "uniform"]
NAMES = {"sequential": "Tuần tự", "working_set": "Working set (3 khoá)", "zipf": "Zipf (s = 1)",
         "uniform": "Ngẫu nhiên đều"}
SEEDS = [1, 2, 3, 4, 5]


# Đo chi phí, chiều cao và số phép quay của hai cây trên cùng kịch bản.
def run(scenario: str, n: int, seed: int) -> dict[str, float]:
    ops = make_ops(scenario, n, random.Random(seed), searches=4 * n)
    res: dict[str, float] = {}
    searches = [k for op, k in ops if op == "search"]
    freq = Counter(searches)
    m = len(searches)
    res["entropy"] = -sum(c / m * math.log2(c / m) for c in freq.values())
    for name, t in (("splay", SplayTree(record=False)),
                    ("bst", SplayTree(self_adjust=False, record=False))):
        total = search_cost = rot = 0
        for op, k in ops:
            st = getattr(t, op)(k)["stats"]
            total += st["comparisons"]
            rot += st["rotations"]
            if op == "search":
                search_cost += st["comparisons"]
        res[f"{name}_search"] = search_cost / m
        res[f"{name}_total"] = total / len(ops)
        res[f"{name}_height"] = t.height()
        res[f"{name}_rot"] = rot / len(ops)
    return res


# Lấy số nút đã duyệt ở từng thao tác trong kịch bản tuần tự.
def per_op_curve(n: int) -> tuple[list[int], list[int]]:
    ops = make_ops("sequential", n, random.Random(1))
    s, b = SplayTree(record=False), SplayTree(self_adjust=False, record=False)
    cs = [getattr(s, op)(k)["stats"]["comparisons"] for op, k in ops]
    cb = [getattr(b, op)(k)["stats"]["comparisons"] for op, k in ops]
    return cs, cb


# Chạy các thực nghiệm và xuất bảng cùng biểu đồ cho báo cáo.
def main() -> None:
    (OUT / "tables").mkdir(parents=True, exist_ok=True)
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    rows = []
    for sc in SCENARIOS:
        for n in SIZES:
            seeds = [1] if sc == "sequential" else SEEDS
            runs = [run(sc, n, s) for s in seeds]
            avg = {k: statistics.mean(r[k] for r in runs) for k in runs[0]}
            rows.append((sc, n, avg))

    lines = [
        (
            "| Kịch bản | n | log₂n | Entropy H | Splay: nút/lần tìm | BST: nút/lần tìm "
            "| Splay: nút/thao tác (cả dãy) | BST: nút/thao tác (cả dãy) | Splay: quay/thao tác "
            "| Cao cuối (splay / BST) |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for sc, n, a in rows:
        lines.append(
            f"| {NAMES[sc]} | {n} | {math.log2(n):.1f} | {a['entropy']:.2f} "
            f"| {a['splay_search']:.2f} | {a['bst_search']:.2f} | {a['splay_total']:.2f} "
            f"| {a['bst_total']:.2f} | {a['splay_rot']:.2f} "
            f"| {a['splay_height']:.0f} / {a['bst_height']:.0f} |"
        )
    (OUT / "tables" / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    # Hình 1: chi phí trung bình mỗi lần tìm ở n = 1023.
    big = [(sc, a) for sc, n, a in rows if n == SIZES[-1]]
    fig, ax = plt.subplots(figsize=(8, 4))
    xs = range(len(big))
    w = 0.38
    ax.bar([x - w / 2 for x in xs], [a["splay_search"] for _, a in big], w, label="Splay tree",
           color="#f0883e")
    ax.bar([x + w / 2 for x in xs], [a["bst_search"] for _, a in big], w, label="BST thường",
           color="#64748b")
    ax.axhline(math.log2(SIZES[-1]) + 1, ls="--", color="#16a34a", label="log₂n + 1")
    ax.set_xticks(list(xs), [NAMES[sc] for sc, _ in big])
    ax.set_yscale("log")
    ax.set_ylabel("Số nút duyệt mỗi lần tìm (thang log)")
    ax.set_title(f"Chi phí trung bình mỗi lần tìm, n = {SIZES[-1]}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "figures" / "search_cost.png", dpi=160)

    # Hình 2: chi phí từng thao tác, kịch bản tuần tự n = 255.
    cs, cb = per_op_curve(255)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(cb, color="#64748b", label="BST thường")
    ax.plot(cs, color="#f0883e", label="Splay tree")
    ax.axvline(255, color="#94a3b8", ls=":")
    ax.text(128, max(cb) * 0.92, "chèn 1..n", ha="center", color="#475569")
    ax.text(383, max(cb) * 0.92, "tìm 1..n", ha="center", color="#475569")
    ax.set_xlabel("Thứ tự thao tác")
    ax.set_ylabel("Số nút duyệt")
    ax.set_title("Kịch bản tuần tự, n = 255: một lần tốn kém, rồi rẻ dần (khấu hao)")
    ax.legend(loc="center right")
    fig.tight_layout()
    fig.savefig(OUT / "figures" / "sequential_curve.png", dpi=160)
    print("cumulative splay", sum(cs), "bst", sum(cb))


if __name__ == "__main__":
    main()
