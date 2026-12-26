"""Nén và giải nén dữ liệu bằng splay tree (slide 14–18).
Nén và giải nén chuỗi ký tự
Bước 1: dựng cây nhị phân đầy đủ (hoặc gần đầy đủ) có các chữ cái ở lá.
Bước 2: đọc từng ký tự, ghi đường đi từ gốc tới lá (0 = trái, 1 = phải), rồi quay nút cha của
lá đó về gốc. Giải nén làm ngược lại với cùng quy tắc splay, nên hai bên luôn có cùng cây.

Ví dụ trong slide: bảng chữ cái {a, b, c, d}, xâu "aabcd" → "00010101".
"""

from __future__ import annotations

from typing import Any

from .core import Node, SplayCore, snapshot


class CodeTree(SplayCore):
    # Kiểm tra bảng chữ cái và dựng cây mã ban đầu.
    def __init__(self, alphabet: list[str]) -> None:
        super().__init__()
        if len(alphabet) < 2:
            raise ValueError("Bảng chữ cái cần ít nhất 2 ký tự.")
        if len(set(alphabet)) != len(alphabet):
            raise ValueError("Bảng chữ cái có ký tự trùng.")
        self.leaves: dict[str, Node] = {}
        self.root = self._build(alphabet)

    # Dựng cây mã đệ quy với mỗi ký tự nằm ở một lá.
    def _build(self, letters: list[str]) -> Node:
        if len(letters) == 1:
            leaf = self._new_node(letters[0], letters[0])
            self.leaves[letters[0]] = leaf
            return leaf
        mid = (len(letters) + 1) // 2
        node = self._new_node(None, "")
        node.left = self._build(letters[:mid])
        node.right = self._build(letters[mid:])
        node.left.parent = node
        node.right.parent = node
        return node

    # Lấy cấu trúc hiện tại của cây mã.
    def state(self) -> list[dict[str, Any]]:
        return snapshot([self.root])

    # Lấy mã bit và đường đi từ gốc đến lá.
    def _code_of(self, leaf: Node) -> tuple[str, list[Node]]:
        bits: list[str] = []
        path = [leaf]
        cur = leaf
        while cur.parent is not None:
            bits.append("0" if cur.parent.left is cur else "1")
            cur = cur.parent
            path.append(cur)
        return "".join(reversed(bits)), list(reversed(path))

    # Đưa nút cha của lá vừa xử lý về gốc.
    def _splay_parent(self, leaf: Node) -> None:
        p = leaf.parent
        if p is None or p.parent is None:
            self._record("done", f"Cha của lá '{leaf.label}' đã là gốc, không cần quay.", 16,
                         [leaf])
            return
        self._record("path", f"Quay nút cha của lá '{leaf.label}' về gốc.", 16, [p])
        self._splay(p)
        self.root = p
        self._record("done", f"Cha của '{leaf.label}' đã là gốc.", 16, [p])

    # Mã hóa chuỗi thành dãy bit và ghi các bước splay.
    def encode(self, text: str) -> dict[str, Any]:
        self._begin()
        out: list[str] = []
        self._record("start", "Bước 1: cây nhị phân đầy đủ, các chữ cái ở lá.", 15)
        for i, ch in enumerate(text):
            leaf = self.leaves.get(ch)
            if leaf is None:
                raise ValueError(f"Ký tự '{ch}' không có trong bảng chữ cái.")
            code, path = self._code_of(leaf)
            out.append(code)
            self._record(
                "emit",
                f"Ký tự thứ {i + 1} '{ch}': đi từ gốc tới lá được mã {code}.",
                16,
                path,
                bits="".join(out),
                code=code,
                pos=i,
            )
            self._splay_parent(leaf)
        steps, stats = self._end()
        return {"bits": "".join(out), "steps": steps, "stats": stats}

    # Đọc dãy bit để khôi phục chuỗi và ghi các bước splay.
    def decode(self, bits: str) -> dict[str, Any]:
        self._begin()
        out: list[str] = []
        self._record("start", "Bước 1: dựng lại đúng cây ban đầu như bên nén.", 17)
        assert self.root is not None
        cur = self.root
        path = [cur]
        for consumed, b in enumerate(bits, 1):
            if b not in "01":
                raise ValueError(f"Bit không hợp lệ: '{b}'.")
            nxt = cur.left if b == "0" else cur.right
            assert nxt is not None
            cur = nxt
            path.append(cur)
            if cur.is_leaf:
                out.append(cur.label)
                self._record(
                    "emit",
                    f"Đọc tới bit thứ {consumed}: gặp lá '{cur.label}' → ghi ra '{cur.label}'.",
                    17,
                    path,
                    text="".join(out),
                    pos=consumed,
                )
                self._splay_parent(cur)
                assert self.root is not None
                cur = self.root
                path = [cur]
        if cur is not self.root:
            raise ValueError("Dãy bit kết thúc giữa chừng, không tới được lá.")
        steps, stats = self._end()
        return {"text": "".join(out), "steps": steps, "stats": stats}
