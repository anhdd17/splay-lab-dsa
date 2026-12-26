"""Các kịch bản truy cập dùng chung cho tab So sánh và script thực nghiệm."""

from __future__ import annotations

import random

SCENARIO_TEXT = {
    "sequential": "Chèn 1..n theo thứ tự tăng dần, rồi tìm lần lượt 1..n.",
    "working_set": "Cây ngẫu nhiên n khoá, rồi tìm lặp đi lặp lại một nhóm nhỏ 3 khoá.",
    "zipf": "Cây ngẫu nhiên n khoá, rồi tìm theo phân bố Zipf (s = 1): ít khoá được tìm rất nhiều.",
    "uniform": "Cây ngẫu nhiên n khoá, rồi tìm ngẫu nhiên đều các khoá.",
}


# Lấy mẫu các khóa ngẫu nhiên không trùng nhau.
def random_keys(n: int, rng: random.Random) -> list[int]:
    return rng.sample(range(1, max(100, 3 * n)), n)


def make_ops(scenario: str, n: int, rng: random.Random, searches: int | None = None
             ) -> list[tuple[str, int]]:
    """Dãy thao tác: chèn n khoá, sau đó `searches` lần tìm (mặc định 2n; tuần tự: n)."""
    if scenario == "sequential":
        return [("insert", k) for k in range(1, n + 1)] + \
               [("search", k) for k in range(1, n + 1)]
    m = searches if searches is not None else 2 * n
    keys = random_keys(n, rng)
    ops = [("insert", k) for k in keys]
    if scenario == "working_set":
        hot = rng.sample(keys, 3)
        ops += [("search", rng.choice(hot)) for _ in range(m)]
    elif scenario == "zipf":
        order = keys[:]
        rng.shuffle(order)
        weights = [1 / (i + 1) for i in range(n)]
        ops += [("search", k) for k in rng.choices(order, weights=weights, k=m)]
    elif scenario == "uniform":
        ops += [("search", rng.choice(keys)) for _ in range(m)]
    else:
        raise ValueError(f"Kịch bản không hợp lệ: {scenario}")
    return ops
