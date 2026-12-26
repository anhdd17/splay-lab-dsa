"""Gợi ý từ theo tiền tố, ưu tiên từ vừa dùng — một ứng dụng của tính chất splay.

Từ điển là một SplayTree với khoá là chuỗi. Mỗi khi người dùng CHỌN một từ, cây tìm kiếm từ đó
và quay nó về gốc (slide 8); từ mới thì được chèn rồi quay về gốc (slide 11). Vì vậy từ dùng
gần đây nằm gần gốc, và gợi ý xếp theo độ sâu: nông hơn = dùng gần đây hơn.

Gõ tiền tố chỉ là thao tác đọc, không hiệu chỉnh cây, để thứ tự gợi ý phản ánh đúng lịch sử chọn.
"""

from __future__ import annotations

import re
from typing import Any

from .core import Node, depth_of, snapshot
from .tree import SplayTree

DEFAULT_WORDS = [
    "amortized", "avl", "binary", "cache", "cost", "delete", "depth", "heap", "insert", "key",
    "leaf", "node", "parent", "path", "query", "range", "root", "rotate", "search", "sort",
    "splay", "split", "tarjan", "tree", "zag", "zig",
]


MAX_WORD_LEN = 20


def parse_words(text: str) -> list[str]:
    """Tách chuỗi người dùng nhập (cách nhau bởi dấu phẩy, chấm phẩy, khoảng trắng, xuống dòng)
    thành danh sách từ viết thường, bỏ trùng, giữ thứ tự nhập. Từ không hợp lệ → ValueError."""
    words: list[str] = []
    for raw in re.split(r"[\s,;]+", text.strip()):
        if not raw:
            continue
        w = raw.lower()
        if not w.isalpha():
            raise ValueError(f"'{raw}' không hợp lệ: chỉ nhận từ gồm chữ cái.")
        if len(w) > MAX_WORD_LEN:
            raise ValueError(f"'{raw}' dài quá {MAX_WORD_LEN} ký tự.")
        if w not in words:
            words.append(w)
    if not words:
        raise ValueError("Chưa nhập từ nào.")
    return words


class Autocomplete:
    # Dựng cây từ điển từ danh sách từ ban đầu.
    def __init__(self, words: list[str] | None = None, seed_order: int = 7) -> None:
        self.tree = SplayTree()
        words = sorted({w.lower() for w in (words or DEFAULT_WORDS)})
        # Chèn theo thứ tự "nhảy cóc" để cây ban đầu không bị lệch hẳn về một phía.
        order = sorted(words, key=lambda w: (hash_stable(w, seed_order), w))
        self.tree.build(order, splay=False)

    # Lấy cấu trúc cây từ điển, số từ và chiều cao.
    def state(self) -> dict[str, Any]:
        return {"tree": snapshot([self.tree.root]), "size": self.tree.size,
                "height": self.tree.height()}

    # Gợi ý từ khớp tiền tố, ưu tiên các nút gần gốc.
    def suggest(self, prefix: str, k: int = 5) -> dict[str, Any]:
        prefix = prefix.lower()
        path: list[Node] = []
        matches: list[Node] = []
        cur = self.tree.root
        # Xuống tới nút đầu tiên khớp tiền tố (hoặc hết đường), như tìm kiếm BST.
        while cur is not None:
            path.append(cur)
            if cur.key.startswith(prefix):
                break
            cur = cur.left if prefix < cur.key else cur.right
        if cur is not None:
            self._collect(cur, prefix, matches)
        matches.sort(key=lambda n: (depth_of(n), n.key))
        return {
            "prefix": prefix,
            "suggestions": [{"word": n.key, "depth": depth_of(n), "id": n.id}
                            for n in matches[:k]],
            "matches": [n.id for n in matches],
            "path": [n.id for n in path],
            "tree": snapshot([self.tree.root]),
        }

    def _collect(self, node: Node | None, prefix: str, out: list[Node]) -> None:
        """Mọi nút khớp tiền tố nằm trong cây con của nút khớp đầu tiên trên đường tìm."""
        stack = [node]
        while stack:
            n = stack.pop()
            if n is None:
                continue
            if n.key.startswith(prefix):
                out.append(n)
                stack.append(n.left)
                stack.append(n.right)
            elif n.key < prefix:
                stack.append(n.right)
            else:
                stack.append(n.left)

    def add_words(self, words: list[str], max_size: int | None = None) -> dict[str, Any]:
        """Thêm từ vào từ điển: mỗi từ được chèn như BST rồi splay về gốc (slide 11).

        Từ đã có thì không chèn lại, nhưng vẫn được splay về gốc (slide 11, bước 2).
        Các bước của từng từ được nối lại thành một animation.
        """
        existing = set(self.tree.keys())
        new = [w for w in words if w not in existing]
        if max_size is not None and self.tree.size + len(new) > max_size:
            room = max_size - self.tree.size
            raise ValueError(f"Từ điển tối đa {max_size} từ để còn vẽ được; "
                             f"chỉ còn chỗ cho {max(room, 0)} từ mới.")
        steps: list[dict[str, Any]] = []
        rotations = comparisons = 0
        for w in words:
            res = self.tree.insert(w)
            steps += res["steps"]
            rotations += res["stats"]["rotations"]
            comparisons += res["stats"]["comparisons"]
        return {
            "added": new,
            "existed": [w for w in words if w in existing],
            "steps": steps,
            "stats": {"rotations": rotations, "comparisons": comparisons, "depth": None},
            "size": self.tree.size,
            "height": self.tree.height(),
        }

    def delete_word(self, word: str) -> dict[str, Any]:
        """Xóa từ khỏi từ điển theo cách 2 của slide 12: splay, tách, nối."""
        res = self.tree.delete(word.strip().lower())
        res["word"] = word.strip().lower()
        return res

    # Đưa từ được chọn về gốc, thêm từ nếu chưa có.
    def select(self, word: str) -> dict[str, Any]:
        word = word.strip().lower()
        if not word:
            raise ValueError("Từ rỗng.")
        res = self.tree.search(word)
        if not res["found"]:
            res = self.tree.insert(word)
            res["inserted"] = True
        else:
            res["inserted"] = False
        res["word"] = word
        return res


# Tính mã băm ổn định để xếp thứ tự chèn từ ban đầu.
def hash_stable(word: str, seed: int) -> int:
    h = seed
    for ch in word:
        h = (h * 131 + ord(ch)) % 1_000_003
    return h
