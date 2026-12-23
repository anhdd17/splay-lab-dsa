from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from splayviz.core import Node, inorder
from splayviz.tree import SplayTree


def shape(n: Node | None) -> object:
    """Hình cây dạng (khoá, trái, phải) để so sánh với hình vẽ trong slide."""
    if n is None:
        return None
    return (n.key, shape(n.left), shape(n.right))


def check_invariants(t: SplayTree) -> None:
    keys = t.keys()
    assert keys == sorted(keys)
    assert len(keys) == t.size
    if t.root is not None:
        assert t.root.parent is None
    for n in inorder(t.root):
        for c in (n.left, n.right):
            if c is not None:
                assert c.parent is n


def actions(res: dict) -> list[str]:
    return [s["action"] for s in res["steps"]]


# ---- từng trường hợp splay (slide 5–7) -------------------------------------------------------
def test_zig_slide5() -> None:
    t = SplayTree()
    t.build([2, 1])  # P=2 là gốc, X=1 là con trái
    res = t.search(1)
    assert "zig" in actions(res)
    assert shape(t.root) == (1, None, (2, None, None))
    assert res["stats"]["rotations"] == 1


def test_zag_slide5() -> None:
    t = SplayTree()
    t.build([1, 2])
    res = t.search(2)
    assert "zag" in actions(res)
    assert shape(t.root) == (2, (1, None, None), None)


def test_zig_zig_slide6() -> None:
    # G=3, P=2, X=1 cùng phía trái → quay P quanh G trước, rồi X quanh P.
    t = SplayTree()
    t.build([3, 2, 1])
    res = t.search(1)
    assert "zig-zig" in actions(res)
    assert shape(t.root) == (1, None, (2, None, (3, None, None)))


def test_zag_zig_slide7() -> None:
    # X=2 là con phải của P=1, P là con trái của G=3.
    t = SplayTree()
    t.build([3, 1, 2])
    res = t.search(2)
    assert "zag-zig" in actions(res)
    assert shape(t.root) == (2, (1, None, None), (3, None, None))


def test_zig_zag_slide7() -> None:
    t = SplayTree()
    t.build([1, 3, 2])
    res = t.search(2)
    assert "zig-zag" in actions(res)
    assert shape(t.root) == (2, (1, None, None), (3, None, None))


# ---- tìm kiếm (slide 8) -----------------------------------------------------------------------
def test_search_miss_splays_last_node() -> None:
    t = SplayTree()
    t.build([50, 30, 70, 20, 40])
    res = t.search(35)  # đường đi 50 → 30 → 40, dừng ở 40
    assert not res["found"]
    assert t.root is not None and t.root.key == 40
    check_invariants(t)


# ---- chèn (slide 11) --------------------------------------------------------------------------
def test_insert_splays_new_node_and_duplicate() -> None:
    t = SplayTree()
    t.build([50, 30, 70])
    t.insert(60)
    assert t.root is not None and t.root.key == 60
    res = t.insert(30)
    assert res["inserted"] is False
    assert t.root.key == 30 and t.size == 4


def test_insert_without_splay_option() -> None:
    t = SplayTree()
    t.build([50, 30])
    t.insert(40, splay=False)
    assert t.root is not None and t.root.key == 50


# ---- xóa: đúng ví dụ "Xóa 8" ở slide 13 -------------------------------------------------------
def test_delete_8_matches_slide13() -> None:
    t = SplayTree()
    t.build([10, 5, 15, 2, 8, 13, 20, 6, 9])
    assert shape(t.root) == (
        10,
        (5, (2, None, None), (8, (6, None, None), (9, None, None))),
        (15, (13, None, None), (20, None, None)),
    )
    res = t.delete(8)
    acts = actions(res)
    # splay 8 bằng Zag-Zig, tách, splay nút phải cùng 6 của L bằng Zag, nối R, xóa.
    assert acts.index("zag-zig") < acts.index("split") < acts.index("zag") < acts.index("join")
    assert acts[-1] == "remove"
    assert shape(t.root) == (
        6,
        (5, (2, None, None), None),
        (10, (9, None, None), (15, (13, None, None), (20, None, None))),
    )
    check_invariants(t)


def test_delete_missing_splays_last_node() -> None:
    t = SplayTree()
    t.build([10, 5, 15])
    res = t.delete(7)
    assert res["deleted"] is False and t.root is not None and t.root.key == 5
    assert t.size == 3


def test_delete_with_empty_left_uses_right() -> None:
    t = SplayTree()
    t.build([1, 2, 3])
    t.delete(1)
    assert t.keys() == [2, 3]
    check_invariants(t)


def test_split_step_shows_forest() -> None:
    t = SplayTree()
    t.build([10, 5, 15])
    res = t.delete(10)
    split = next(s for s in res["steps"] if s["action"] == "split")
    trees = {n["tree"] for n in split["tree"]}
    assert trees == {0, 1, 2}  # L, delete_node, R
    assert [n["role"] for n in split["tree"] if n["label"] == "10"] == ["delete"]


# ---- in-order layout giữ nguyên cột khi quay ---------------------------------------------------
def test_snapshot_columns_stable_across_rotations() -> None:
    t = SplayTree()
    t.build([5, 3, 8, 1, 4, 7, 9])
    res = t.search(4)
    cols = [{n["label"]: n["x"] for n in s["tree"]} for s in res["steps"]]
    assert all(c == cols[0] for c in cols)


# ---- tính chất ngẫu nhiên: so với tập hợp Python -----------------------------------------------
ops = st.lists(
    st.tuples(st.sampled_from(["insert", "delete", "search"]), st.integers(0, 40)),
    max_size=120,
)


@settings(max_examples=300, deadline=None)
@given(ops, st.booleans())
def test_matches_python_set(seq: list[tuple[str, int]], self_adjust: bool) -> None:
    t = SplayTree(self_adjust=self_adjust)
    ref: set[int] = set()
    for op, k in seq:
        if op == "insert":
            res = t.insert(k)
            assert res["inserted"] == (k not in ref)
            ref.add(k)
        elif op == "delete":
            res = t.delete(k)
            assert res["deleted"] == (k in ref)
            ref.discard(k)
        else:
            res = t.search(k)
            assert res["found"] == (k in ref)
            if self_adjust and ref:
                assert t.root is not None
                if k in ref:
                    assert t.root.key == k
        check_invariants(t)
        assert t.keys() == sorted(ref)
