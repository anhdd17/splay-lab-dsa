from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from splayviz import autocomplete
from splayviz.api import app

client = TestClient(app)
H = {"X-Session": "test"}


# Kiểm tra trang chủ và các tài nguyên tĩnh tải được.
def test_index_and_static() -> None:
    assert client.get("/").status_code == 200
    for asset in (
        "style.css", "vendor/d3.min.js", "app.js", "file-ui.js",
        "file-worker.js", "file-codec.js", "file-sections.js",
    ):
        assert client.get(f"/static/{asset}").status_code == 200, asset
    assert client.get("/static/tests/file-codec.test.mjs").status_code == 404


# Kiểm tra luồng dựng cây và xóa khóa 8 qua API.
def test_tree_flow_slide13() -> None:
    r = client.post("/api/tree/reset", json={"preset": "slide13"}, headers=H).json()
    assert r["size"] == 9
    r = client.post("/api/tree/op", json={"op": "delete", "key": 8}, headers=H).json()
    assert r["deleted"] is True
    assert next(s for s in r["steps"] if s["action"] == "zag-zig")["slide"] == 7
    r = client.post("/api/tree/op", json={"op": "search", "key": 20}, headers=H).json()
    assert r["found"] is True and r["steps"][-1]["tree"][0]["label"]


# Kiểm tra kết quả mã hóa và giải mã qua API.
def test_code_endpoints() -> None:
    r = client.post("/api/code/encode", json={"alphabet": "abcd", "text": "aabcd"}).json()
    assert r["bits"] == "00010101"
    r = client.post("/api/code/decode", json={"alphabet": "abcd", "bits": "00010101"}).json()
    assert r["text"] == "aabcd"
    assert client.post("/api/code/encode", json={"alphabet": "ab", "text": "z"}).status_code == 400


# Kiểm tra thứ tự gợi ý sau khi chọn từ qua API.
def test_autocomplete_endpoints(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(autocomplete, "DEFAULT_WORDS", ["đà lạt", "đà nẵng", "dạ lan"])
    client.post("/api/ac/reset", headers=H)
    selected = client.post("/api/ac/select", json={"word": "DA NANG"}, headers=H)
    assert selected.status_code == 200
    assert selected.json()["word"] == "đà nẵng" and selected.json()["inserted"] is False
    suggestions = client.post("/api/ac/suggest", json={"prefix": "ĐÀ"}, headers=H).json()
    assert suggestions["suggestions"][0]["word"] == "đà nẵng"


# Kiểm tra Splay duyệt ít nút hơn BST trong kịch bản tuần tự.
def test_compare_sequential_splay_wins_overall() -> None:
    r = client.post("/api/compare/run", json={"scenario": "sequential", "n": 31},
                    headers=H).json()
    total = {k: sum(f[k]["stats"]["comparisons"] for f in r["frames"]) for k in ("splay", "bst")}
    assert total["splay"] < total["bst"]
    assert r["frames"][30]["bst"]["height"] == 30  # BST suy biến thành đường thẳng


# Kiểm tra việc thêm và xóa từ qua API.
def test_ac_add_and_delete_endpoints() -> None:
    client.post("/api/ac/reset", headers=H)
    n = client.get("/api/ac/state", headers=H).json()["size"]
    r = client.post("/api/ac/add", json={"text": "treap, rope"}, headers=H).json()
    assert r["added"] == ["treap", "rope"] and r["size"] == n + 2
    assert client.post("/api/ac/add", json={"text": "abc123"}, headers=H).status_code == 400
    r = client.post("/api/ac/delete", json={"word": "treap"}, headers=H).json()
    assert r["deleted"] is True and r["size"] == n + 1
    assert client.post("/api/ac/delete", json={"word": "a b"}, headers=H).status_code == 400
