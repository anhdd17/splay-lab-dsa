from __future__ import annotations

import pytest

from splayviz.autocomplete import Autocomplete, parse_words


# Kiểm tra kết quả chứa đủ các từ khớp tiền tố.
def test_prefix_matches_are_complete() -> None:
    words = ["splay", "split", "sort", "stack", "tree", "spline", "sp", "s"]
    ac = Autocomplete(words)
    res = ac.suggest("sp", k=100)
    assert sorted(s["word"] for s in res["suggestions"]) == ["sp", "splay", "spline", "split"]


# Kiểm tra từ vừa chọn được ưu tiên gợi ý.
def test_selected_word_becomes_top_suggestion() -> None:
    ac = Autocomplete(["range", "root", "rotate"])
    ac.select("rotate")
    assert ac.suggest("r")["suggestions"][0]["word"] == "rotate"
    ac.select("root")
    sug = {s["word"]: s["depth"] for s in ac.suggest("r")["suggestions"]}
    assert next(iter(sug)) == "root"
    # Độ sâu chỉ phản ánh gần đúng thứ tự dùng (working-set): rotate không sâu hơn range.
    assert sug["rotate"] <= sug["range"]


# Kiểm tra tiền tố tiếng Việt với chữ hoa, chữ thường và dấu Unicode tổ hợp.
def test_vietnamese_prefix_ignores_case_and_accents() -> None:
    ac = Autocomplete(["Đà Lạt", "đà nẵng", "dạ lan", "đồng nai", "má", "mà"])
    for prefix in ("DA", "ĐÀ", "đa\u0300"):
        result = ac.suggest(prefix)
        assert {s["word"] for s in result["suggestions"]} == {"đà lạt", "đà nẵng", "dạ lan"}
        assert result["path"][-1] in result["matches"]
    assert {s["word"] for s in ac.suggest("MA")["suggestions"]} == {"má", "mà"}


# Kiểm tra chọn lại từ bằng dạng không dấu và ưu tiên cách viết chính xác.
def test_select_vietnamese_word_keeps_spelling() -> None:
    ac = Autocomplete(["đà nẵng", "má", "mà"])
    result = ac.select("DA NANG", max_size=3)
    assert result["word"] == "đà nẵng" and result["inserted"] is False
    assert ac.suggest("da")["suggestions"][0]["depth"] == 0
    ac.select("mà")
    assert ac.select("MA\u0301")["word"] == "má"
    assert ac.tree.size == 3


# Kiểm tra gõ tiền tố giữ nguyên cấu trúc cây.
def test_suggest_does_not_restructure() -> None:
    ac = Autocomplete()
    before = ac.state()["tree"]
    ac.suggest("s")
    assert ac.state()["tree"] == before


# Kiểm tra chọn từ mới sẽ chèn từ vào cây.
def test_select_new_word_inserts() -> None:
    ac = Autocomplete()
    n = ac.tree.size
    res = ac.select("Treap")
    assert res["inserted"] is True and ac.tree.size == n + 1
    assert ac.tree.root is not None and ac.tree.root.key == "treap"


# Kiểm tra tách từ, bỏ trùng và từ chối đầu vào sai.
def test_parse_words() -> None:
    assert parse_words("Heap, trie;  heap\nqueue") == ["heap", "trie", "queue"]
    assert parse_words("cây  nhịphân") == ["cây", "nhịphân"]
    for bad in ["", " , ", "abc1", "x" * 21]:
        with pytest.raises(ValueError):
            parse_words(bad)


# Kiểm tra thêm nhiều từ và đưa từ cuối về gốc.
def test_add_words_inserts_and_splays_last() -> None:
    ac = Autocomplete(["tree", "splay"])
    res = ac.add_words(["heap", "trie", "splay"])
    assert res["added"] == ["heap", "trie"] and res["existed"] == ["splay"]
    assert ac.tree.size == 4 and ac.tree.keys() == ["heap", "splay", "tree", "trie"]
    assert ac.tree.root is not None and ac.tree.root.key == "splay"  # từ cuối cùng được splay
    assert any(s["action"] == "insert" for s in res["steps"])


# Kiểm tra việc thêm từ tuân thủ giới hạn từ điển.
def test_add_words_respects_capacity() -> None:
    ac = Autocomplete(["a", "b"])
    with pytest.raises(ValueError):
        ac.add_words(["c", "d"], max_size=3)
    assert ac.tree.size == 2


# Kiểm tra trạng thái từ điển sau khi xóa từ.
def test_delete_word() -> None:
    ac = Autocomplete(["heap", "splay", "tree"])
    res = ac.delete_word("Splay")
    assert res["deleted"] is True and ac.tree.keys() == ["heap", "tree"]
    assert ac.delete_word("zzz")["deleted"] is False
