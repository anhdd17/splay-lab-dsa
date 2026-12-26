"""Lõi splay dùng chung: nút, phép quay, splay từ dưới lên (bottom-up) và ghi lại từng bước.

Bám sát Lecture 4 – Splay tree:
  * slide 5: Zig (Zag)            – cha của X là gốc
  * slide 6: Zig-Zig (Zag-Zag)    – X và P cùng phía
  * slide 7: Zig-Zag (Zag-Zig)    – X và P khác phía

Quy ước tên (khớp ví dụ xóa 8 ở slide 13):
  "zig" = X là con TRÁI của cha (quay phải), "zag" = X là con PHẢI của cha (quay trái).
  Bước đôi ghép tên vị trí của X (so với P) rồi của P (so với G): X phải của P, P trái của G
  → "zag-zig".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SLIDE_OF_CASE = {
    "zig": 5,
    "zag": 5,
    "zig-zig": 6,
    "zag-zag": 6,
    "zig-zag": 7,
    "zag-zig": 7,
}


class Node:
    __slots__ = ("id", "key", "label", "left", "parent", "right")

    # Tạo nút với khóa, nhãn và mã định danh.
    def __init__(self, key: Any, label: str, node_id: int) -> None:
        self.key = key
        self.label = label
        self.id = node_id
        self.left: Node | None = None
        self.right: Node | None = None
        self.parent: Node | None = None

    # Kiểm tra nút có phải là lá.
    @property
    def is_leaf(self) -> bool:
        return self.left is None and self.right is None


@dataclass
class Step:
    """Một khung hình của animation: trạng thái rừng cây sau bước này."""

    action: str
    message: str
    slide: int | None
    focus: list[int]
    tree: list[dict[str, Any]]
    extra: dict[str, Any] = field(default_factory=dict)

    # Chuyển bước mô phỏng thành dữ liệu gửi cho giao diện.
    def to_dict(self) -> dict[str, Any]:
        return {
            "action": self.action,
            "message": self.message,
            "slide": self.slide,
            "focus": self.focus,
            "tree": self.tree,
            "extra": self.extra,
        }


@dataclass
class Stats:
    comparisons: int = 0  # số nút đã duyệt trên đường tìm kiếm
    rotations: int = 0
    depth: int | None = None  # độ sâu nút được truy cập TRƯỚC khi splay

    # Chuyển số liệu thao tác thành từ điển.
    def to_dict(self) -> dict[str, Any]:
        return {"comparisons": self.comparisons, "rotations": self.rotations, "depth": self.depth}


# Đi ngược theo các nút cha để tìm gốc.
def climb(node: Node) -> Node:
    while node.parent is not None:
        node = node.parent
    return node


# Đếm số cạnh từ nút đến gốc.
def depth_of(node: Node) -> int:
    d = 0
    while node.parent is not None:
        node = node.parent
        d += 1
    return d


# Tìm nút ngoài cùng bên phải của cây con.
def rightmost(node: Node) -> Node:
    while node.right is not None:
        node = node.right
    return node


# Duyệt cây theo thứ tự trái, gốc, phải.
def inorder(root: Node | None) -> list[Node]:
    out: list[Node] = []
    stack: list[Node] = []
    cur = root
    while stack or cur is not None:
        while cur is not None:
            stack.append(cur)
            cur = cur.left
        cur = stack.pop()
        out.append(cur)
        cur = cur.right
    return out


def height(root: Node | None) -> int:
    """Chiều cao theo số cạnh; cây rỗng = -1."""
    if root is None:
        return -1
    best = 0
    stack = [(root, 0)]
    while stack:
        n, d = stack.pop()
        best = max(best, d)
        if n.left is not None:
            stack.append((n.left, d + 1))
        if n.right is not None:
            stack.append((n.right, d + 1))
    return best


def snapshot(roots: list[Node | None], roles: dict[int, str] | None = None) -> list[dict[str, Any]]:
    """Chụp rừng cây thành danh sách nút cho frontend.

    Toạ độ x = thứ hạng trung thứ tự (in-order) trên cả rừng. Vì phép quay giữ nguyên thứ tự
    trung thứ tự, mỗi nút giữ nguyên cột của mình khi quay — chỉ độ sâu thay đổi, nên animation
    cho thấy rõ nút "leo" lên gốc.
    """
    roles = roles or {}
    out: list[dict[str, Any]] = []
    rank = 0
    for t, root in enumerate(roots):
        if root is None:
            continue
        for n in inorder(root):
            p = n.parent
            out.append(
                {
                    "id": n.id,
                    "label": n.label,
                    "x": rank,
                    "depth": depth_of(n),
                    "parent": p.id if p is not None else None,
                    "side": None if p is None else ("L" if p.left is n else "R"),
                    "leaf": n.is_leaf,
                    "tree": t,
                    "role": roles.get(n.id),
                }
            )
            rank += 1
    return out


class SplayCore:
    """Phần chung của mọi cây splay: phép quay, splay bottom-up và ghi bước."""

    # Khởi tạo gốc cây và trạng thái ghi bước.
    def __init__(self, record: bool = True) -> None:
        # record=False: không chụp cây sau từng bước (dùng khi đo trên cây lớn).
        self.record = record
        self.root: Node | None = None
        self._next_id = 0
        self._steps: list[Step] | None = None
        self._stats = Stats()
        # Các nút đại diện cho từng cây trong rừng đang hiển thị (dùng khi tách cây lúc xóa).
        self._forest: list[Node | None] | None = None
        self._roles: dict[int, str] = {}

    # ---- tạo nút -------------------------------------------------------------------------
    # Tạo nút với mã định danh mới.
    def _new_node(self, key: Any, label: str) -> Node:
        self._next_id += 1
        return Node(key, label, self._next_id)

    # ---- ghi bước ------------------------------------------------------------------------
    # Đặt lại bộ đếm và bắt đầu ghi thao tác mới.
    def _begin(self) -> None:
        self._steps = [] if self.record else None
        self._stats = Stats()
        self._roles = {}

    # Kết thúc ghi và trả về các bước cùng số liệu.
    def _end(self) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        steps = [s.to_dict() for s in (self._steps or [])]
        self._steps = None
        self._forest = None
        self._roles = {}
        return steps, self._stats.to_dict()

    # Lấy các gốc cần hiển thị ở bước hiện tại.
    def _view(self) -> list[Node | None]:
        if self._forest is None:
            return [self.root]
        return [climb(n) if n is not None else None for n in self._forest]

    # Lưu trạng thái cây và các nút cần tô sáng của một bước.
    def _record(
        self,
        action: str,
        message: str,
        slide: int | None = None,
        focus: list[Node] | None = None,
        **extra: Any,
    ) -> None:
        if self._steps is None:
            return
        self._steps.append(
            Step(
                action=action,
                message=message,
                slide=slide,
                focus=[n.id for n in (focus or [])],
                tree=snapshot(self._view(), self._roles),
                extra=extra,
            )
        )

    # ---- phép quay -----------------------------------------------------------------------
    def _rotate_up(self, x: Node) -> None:
        """Quay X lên trên cha P (quay phải nếu X là con trái, quay trái nếu X là con phải)."""
        p = x.parent
        assert p is not None
        g = p.parent
        if x is p.left:
            p.left = x.right
            if x.right is not None:
                x.right.parent = p
            x.right = p
        else:
            p.right = x.left
            if x.left is not None:
                x.left.parent = p
            x.left = p
        p.parent = x
        x.parent = g
        if g is not None:
            if g.left is p:
                g.left = x
            else:
                g.right = x
        if self.root is p:
            self.root = x
        self._stats.rotations += 1

    def _splay(self, x: Node) -> None:
        """Splay từ dưới lên: đưa X về gốc của cây chứa nó (slide 4–7)."""
        while x.parent is not None:
            p = x.parent
            g = p.parent
            x_side = "zig" if x is p.left else "zag"
            if g is None:
                case = x_side
                self._rotate_up(x)
                msg = (
                    f"{case.capitalize()}: cha {p.label} của {x.label} là gốc → "
                    f"quay {'phải' if case == 'zig' else 'trái'} {x.label} quanh {p.label}"
                )
                self._record(case, msg, SLIDE_OF_CASE[case], [x, p])
                continue
            p_side = "zig" if p is g.left else "zag"
            case = f"{x_side}-{p_side}"
            if x_side == p_side:
                # Zig-Zig / Zag-Zag: quay P quanh G trước, rồi quay X quanh P.
                self._rotate_up(p)
                self._rotate_up(x)
                msg = (
                    f"{_title(case)}: {x.label}, cha {p.label}, ông {g.label} cùng phía "
                    f"{'trái' if x_side == 'zig' else 'phải'} → quay {p.label} quanh {g.label} "
                    f"trước, rồi quay {x.label} quanh {p.label}"
                )
            else:
                # Zig-Zag / Zag-Zig: quay X quanh P, rồi quay X quanh G.
                self._rotate_up(x)
                self._rotate_up(x)
                msg = (
                    f"{_title(case)}: {x.label} là con {'trái' if x_side == 'zig' else 'phải'} "
                    f"của {p.label}, {p.label} là con {'trái' if p_side == 'zig' else 'phải'} "
                    f"của {g.label} → quay {x.label} quanh {p.label}, rồi quay {x.label} "
                    f"quanh {g.label}"
                )
            self._record(case, msg, SLIDE_OF_CASE[case], [x, p, g])


# Viết hoa chữ đầu của từng phần trong tên phép quay.
def _title(case: str) -> str:
    return "-".join(part.capitalize() for part in case.split("-"))
