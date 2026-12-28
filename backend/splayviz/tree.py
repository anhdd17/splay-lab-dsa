"""Splay tree theo khoá: tìm kiếm (slide 8), chèn (slide 11), xóa (slide 12–13).

`SplayTree(self_adjust=False)` cho một cây nhị phân tìm kiếm thường (không hiệu chỉnh, xóa theo
cách 1 của slide 12) để so sánh trên cùng một dãy thao tác.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .core import Node, SplayCore, depth_of, height, inorder, rightmost, snapshot

Result = dict[str, Any]


class SplayTree(SplayCore):
    # Khởi tạo cây rỗng và chọn chế độ tự điều chỉnh.
    def __init__(
        self,
        self_adjust: bool = True,
        record: bool = True,
        *,
        order_key: Callable[[Any], Any] = lambda key: key,
    ) -> None:
        super().__init__(record)
        self.self_adjust = self_adjust
        self.size = 0
        self._order_key = order_key

    # ---- tiện ích ------------------------------------------------------------------------
    # Lấy danh sách khóa theo thứ tự của cây.
    def keys(self) -> list[Any]:
        return [n.key for n in inorder(self.root)]

    # Tính chiều cao của cây theo số cạnh.
    def height(self) -> int:
        return height(self.root)

    # Lấy cấu trúc, kích thước và chiều cao hiện tại của cây.
    def state(self) -> Result:
        return {
            "tree": snapshot([self.root]),
            "size": self.size,
            "height": self.height(),
        }

    def _walk(self, key: Any) -> tuple[Node | None, list[Node]]:
        """Tìm như cây nhị phân tìm kiếm. Trả về (nút tìm thấy hoặc None, đường đi)."""
        path: list[Node] = []
        cur = self.root
        order = self._order_key(key)
        while cur is not None:
            path.append(cur)
            self._stats.comparisons += 1
            if key == cur.key:
                return cur, path
            cur = cur.left if order < self._order_key(cur.key) else cur.right
        return None, path

    # Nối nhãn các nút thành chuỗi mô tả đường đi.
    def _path_text(self, path: list[Node]) -> str:
        return " → ".join(n.label for n in path)

    # Đưa nút được truy cập về gốc và ghi bước kết thúc.
    def _finish(self, x: Node | None, what: str) -> None:
        if x is None:
            return
        if x.parent is None:
            self._record("done", f"{what}: {x.label} đã ở gốc, không cần quay.", None, [x])
            return
        self._splay(x)
        self.root = x
        self._record(
            "done",
            f"{what}: {x.label} đã về gốc sau {self._stats.rotations} phép quay.",
            None,
            [x],
        )

    # Gom kết quả, các bước mô phỏng và số liệu thao tác.
    def _result(self, found: bool, **extra: Any) -> Result:
        steps, stats = self._end()
        return {"found": found, "steps": steps, "stats": stats, "size": self.size,
                "height": self.height(), **extra}

    # ---- tìm kiếm (slide 8) --------------------------------------------------------------
    # Tìm khóa, rồi splay nút tìm thấy hoặc nút cuối đã duyệt nếu bật tự điều chỉnh.
    def search(self, key: Any) -> Result:
        self._begin()
        x, path = self._walk(key)
        if not path:
            self._record("empty", "Cây rỗng.")
            return self._result(False)
        last = path[-1]
        target = x if x is not None else last
        self._stats.depth = depth_of(target)
        if x is not None:
            msg = f"Tìm {key}: {self._path_text(path)} → tìm thấy ở độ sâu {self._stats.depth}."
            if self.self_adjust:
                msg += f" Quay {x.label} về gốc."
            self._record("path", msg, 8, path)
        else:
            msg = f"Tìm {key}: {self._path_text(path)} → không có."
            if self.self_adjust:
                msg += f" Quay nút cuối cùng trên đường tìm kiếm ({last.label}) về gốc."
            self._record("path", msg, 8, path)
        if self.self_adjust:
            self._finish(target, "Tìm kiếm")
        return self._result(x is not None)

    # ---- chèn (slide 11) -----------------------------------------------------------------
    def insert(self, key: Any, splay: bool = True) -> Result:
        """Bước 1: chèn như BST. Bước 2 (option): quay nút mới (hoặc nút trùng khoá) về gốc."""
        self._begin()
        do_splay = splay and self.self_adjust
        x, path = self._walk(key)
        if x is not None:
            self._stats.depth = depth_of(x)
            msg = f"Chèn {key}: khoá đã có ({self._path_text(path)})."
            if do_splay:
                msg += f" Bước 2: quay nút trùng khoá {x.label} về gốc."
            self._record("path", msg, 11, path)
            if do_splay:
                self._finish(x, "Chèn")
            return self._result(True, inserted=False)

        node = self._new_node(key, str(key))
        if not path:
            self.root = node
        else:
            parent = path[-1]
            node.parent = parent
            if self._order_key(key) < self._order_key(parent.key):
                parent.left = node
            else:
                parent.right = node
        self.size += 1
        self._stats.depth = depth_of(node)
        where = f"làm con {'trái' if node.parent and node.parent.left is node else 'phải'} của " \
                f"{node.parent.label}" if node.parent else "làm gốc"
        msg = f"Bước 1: chèn {key} như cây nhị phân tìm kiếm, {where}."
        if do_splay and node.parent is not None:
            msg += f" Bước 2: quay {key} về gốc."
        self._record("insert", msg, 11, path + [node])
        if do_splay:
            self._finish(node, "Chèn")
        return self._result(False, inserted=True)

    # ---- xóa (slide 12–13) ---------------------------------------------------------------
    # Xóa khóa theo chế độ của cây, dùng tách và nối khi bật splay.
    def delete(self, key: Any) -> Result:
        if not self.self_adjust:
            return self._delete_bst(key)
        self._begin()
        x, path = self._walk(key)
        if not path:
            self._record("empty", "Cây rỗng.")
            return self._result(False, deleted=False)
        last = path[-1]
        target = x if x is not None else last
        self._stats.depth = depth_of(target)
        if x is None:
            self._record(
                "path",
                f"Xóa {key}: {self._path_text(path)} → không có. "
                f"Quay nút cuối cùng trên đường tìm kiếm ({last.label}) về gốc.",
                12,
                path,
            )
            self._finish(last, "Xóa (không có khoá)")
            return self._result(False, deleted=False)

        self._record("path", f"Xóa {key}: {self._path_text(path)}. Quay nút cần xóa {key} về "
                             f"gốc.", 12, path)
        if x.parent is not None:
            self._splay(x)
            self.root = x
            self._record("splayed", f"{key} đã ở gốc.", 13, [x])

        # Bước 1: tách thành L, delete_node, R.
        left, right = x.left, x.right
        if left is not None:
            left.parent = None
        if right is not None:
            right.parent = None
        x.left = x.right = None
        self._roles = {x.id: "delete"}
        self._forest = [left, x, right]
        self.root = None
        self._record(
            "split",
            f"Bước 1: tách thành 3 cây: L (gốc {left.label if left else '∅'}), "
            f"delete_node = {key}, R (gốc {right.label if right else '∅'}).",
            12,
            [x],
        )

        # Bước 2.
        if left is None:
            new_root = right
            self._forest = [None, x, right]
            self._record("join", "Bước 2: L rỗng → R chính là cây mới.", 12,
                         [right] if right else [])
        else:
            m = rightmost(left)
            self._record("path", f"Bước 2: nút phải cùng của L là {m.label} → quay {m.label} "
                                 f"về gốc của L.", 12, [m])
            if m.parent is not None:
                self._splay(m)
            m.right = right
            if right is not None:
                right.parent = m
            new_root = m
            self._forest = [m, x]
            self._record(
                "join",
                f"Bước 2: {m.label} là gốc của L và không có con phải → nối R"
                f"{' (gốc ' + right.label + ')' if right else ' (rỗng)'} làm con phải của "
                f"{m.label}.",
                12,
                [m] + ([right] if right else []),
            )

        # Bước 3.
        self._forest = None
        self._roles = {}
        self.root = new_root
        self.size -= 1
        self._record("remove", f"Bước 3: xóa delete_node {key}.", 12,
                     [new_root] if new_root else [])
        return self._result(True, deleted=True)

    def _delete_bst(self, key: Any) -> Result:
        """Xóa như cây nhị phân tìm kiếm thường (slide 12, cách 1) — dùng cho cây so sánh."""
        self._begin()
        x, path = self._walk(key)
        self._stats.depth = depth_of(path[-1]) if path else None
        if x is None:
            self._record("path", f"Xóa {key}: không có.", 12, path)
            return self._result(False, deleted=False)
        if x.left is None:
            self._transplant(x, x.right)
        elif x.right is None:
            self._transplant(x, x.left)
        else:
            s = x.right
            while s.left is not None:
                s = s.left
                self._stats.comparisons += 1
            if s.parent is not x:
                self._transplant(s, s.right)
                s.right = x.right
                s.right.parent = s
            self._transplant(x, s)
            s.left = x.left
            s.left.parent = s
        self.size -= 1
        self._record("remove", f"Xóa {key} như cây nhị phân tìm kiếm (cách 1).", 12, [])
        return self._result(True, deleted=True)

    # Thay nút cũ bằng gốc cây con mới và cập nhật liên kết cha.
    def _transplant(self, u: Node, v: Node | None) -> None:
        if u.parent is None:
            self.root = v
        elif u is u.parent.left:
            u.parent.left = v
        else:
            u.parent.right = v
        if v is not None:
            v.parent = u.parent

    # ---- dựng cây có sẵn ----------------------------------------------------------------
    def build(self, keys: list[Any], splay: bool = False) -> None:
        """Chèn lần lượt các khoá; mặc định không splay để dựng đúng hình cây cho trước."""
        for k in keys:
            self.insert(k, splay=splay)
