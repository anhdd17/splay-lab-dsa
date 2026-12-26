from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from splayviz.compression import CodeTree


# Kiểm tra mã bit của chuỗi mẫu trong slide.
def test_slide_example_aabcd() -> None:
    res = CodeTree(list("abcd")).encode("aabcd")
    assert res["bits"] == "00010101"


# Kiểm tra giải mã dãy bit mẫu trong slide.
def test_slide_example_decode() -> None:
    res = CodeTree(list("abcd")).decode("00010101")
    assert res["text"] == "aabcd"


# Kiểm tra từng bước mã hóa ghi đúng mã của ký tự.
def test_emit_steps_carry_codes() -> None:
    res = CodeTree(list("abcd")).encode("aabcd")
    codes = [s["extra"]["code"] for s in res["steps"] if s["action"] == "emit"]
    assert codes == ["00", "0", "10", "10", "1"]


# Kiểm tra việc từ chối ký tự lạ và dãy bit sai.
def test_rejects_unknown_char_and_bad_bits() -> None:
    with pytest.raises(ValueError):
        CodeTree(list("ab")).encode("abc")
    with pytest.raises(ValueError):
        CodeTree(list("abc")).decode("0")  # dừng ở nút trong, chưa tới lá


# Kiểm tra nén rồi giải nén trả lại đúng chuỗi ngẫu nhiên.
@settings(max_examples=200, deadline=None)
@given(st.data())
def test_roundtrip(data: st.DataObject) -> None:
    alphabet = data.draw(st.lists(st.sampled_from("abcdefghij"), min_size=2, max_size=10,
                                  unique=True))
    text = data.draw(st.text(alphabet="".join(alphabet), max_size=60))
    bits = CodeTree(alphabet).encode(text)["bits"]
    assert CodeTree(alphabet).decode(bits)["text"] == text
