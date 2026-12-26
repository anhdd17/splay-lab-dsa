"""FastAPI backend: giữ trạng thái cây theo phiên trình duyệt, trả về các bước để frontend vẽ."""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .autocomplete import Autocomplete, parse_words
from .compression import CodeTree
from .scenarios import SCENARIO_TEXT, make_ops, random_keys
from .tree import SplayTree

# Bản cài đặt chứa giao diện trong package. Khi chạy từ mã nguồn, đọc trực tiếp frontend.
STATIC = Path(__file__).resolve().parent / "static"
if not STATIC.is_dir():
    STATIC = Path(__file__).resolve().parents[2] / "frontend" / "public"
MAX_NODES = 80

app = FastAPI(title="SplayLab")


class Session:
    # Khởi tạo các cây dùng trong một phiên trình duyệt.
    def __init__(self) -> None:
        self.tree = SplayTree()
        self.ac = Autocomplete()
        self.cmp_splay = SplayTree()
        self.cmp_bst = SplayTree(self_adjust=False)


_sessions: dict[str, Session] = {}


def session(sid: str | None) -> Session:
    """Lấy hoặc tạo phiên theo header X-Session. Nếu thiếu, các yêu cầu dùng chung phiên default."""
    key = sid or "default"
    if key not in _sessions:
        if len(_sessions) > 200:
            _sessions.clear()
        _sessions[key] = Session()
    return _sessions[key]


# Trả về thứ tự chèn để dựng cây ví dụ ở slide 13.
def _slide13() -> list[int]:
    return [10, 5, 15, 2, 8, 13, 20, 6, 9]


# ---- sân chơi splay --------------------------------------------------------------------------
class ResetReq(BaseModel):
    preset: Literal["empty", "slide13", "random", "sequential"] = "slide13"
    n: int = Field(15, ge=1, le=40)
    seed: int | None = None


class OpReq(BaseModel):
    op: Literal["search", "insert", "delete"]
    key: int = Field(ge=-999, le=999)
    splay: bool = True


# Tạo lại cây theo mẫu người dùng chọn trong tab Sân chơi Splay.
@app.post("/api/tree/reset")
def tree_reset(req: ResetReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    """Thay cây trong tab Sân chơi Splay của phiên hiện tại và trả về trạng thái ban đầu.

    Chọn `preset` để tạo cây rỗng (`empty`), dựng ví dụ xoá 8 (`slide13`),
    tạo `n` khoá ngẫu nhiên (`random`) hoặc chèn từ 1 đến `n` (`sequential`).
    Với `random`, dùng cùng `n` và `seed` để dựng lại cùng một cây.
    """
    s = session(x_session)
    s.tree = SplayTree()
    rng = random.Random(req.seed)
    if req.preset == "slide13":
        s.tree.build(_slide13())
    elif req.preset == "random":
        s.tree.build(random_keys(req.n, rng))
    elif req.preset == "sequential":
        s.tree.build(list(range(1, req.n + 1)), splay=True)
    return s.tree.state()


# Lấy cấu trúc cây, số nút và chiều cao để giao diện vẽ lại cây hiện tại.
@app.get("/api/tree/state")
def tree_state(x_session: str | None = Header(None)) -> dict[str, Any]:
    """Lấy danh sách nút, số nút và chiều cao hiện tại mà không làm thay đổi cây."""
    return session(x_session).tree.state()


# Tìm, chèn hoặc xoá một khoá và trả về từng bước để mô phỏng các phép quay.
@app.post("/api/tree/op")
def tree_op(req: OpReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    """Thực hiện một thao tác trên khoá `key` và trả về kết quả, các bước mô phỏng và thống kê.

    - `search` đưa nút tìm thấy hoặc nút cuối trên đường tìm về gốc.
    - `insert` chèn khoá nếu chưa có. Đặt `splay=false` để bỏ qua bước quay về gốc khi chèn.
    - `delete` đưa nút cần xoá về gốc, xoá nút rồi nối hai cây con.
    """
    t = session(x_session).tree
    if req.op == "search":
        return t.search(req.key)
    if req.op == "insert":
        if t.size >= MAX_NODES:
            raise HTTPException(400, f"Tối đa {MAX_NODES} nút để còn vẽ được.")
        return t.insert(req.key, splay=req.splay)
    return t.delete(req.key)


# ---- autocomplete ----------------------------------------------------------------------------
class SuggestReq(BaseModel):
    prefix: str = Field("", max_length=40)


class SelectReq(BaseModel):
    word: str = Field(min_length=1, max_length=40)


# Đặt lại từ điển và thứ tự gợi ý về trạng thái mặc định.
@app.post("/api/ac/reset")
def ac_reset(x_session: str | None = Header(None)) -> dict[str, Any]:
    """Khôi phục từ điển mặc định của phiên và trả về cây gợi ý ban đầu.

    Thao tác này xoá các thay đổi trong từ điển và thứ tự ưu tiên do các lần chọn từ trước.
    """
    s = session(x_session)
    s.ac = Autocomplete()
    return s.ac.state()


# Lấy cây từ điển hiện tại, số từ và chiều cao của cây.
@app.get("/api/ac/state")
def ac_state(x_session: str | None = Header(None)) -> dict[str, Any]:
    """Lấy cấu trúc cây từ điển, số từ và chiều cao hiện tại mà không đổi thứ tự gợi ý."""
    return session(x_session).ac.state()


# Gợi ý tối đa 5 từ khớp với tiền tố đang gõ, ưu tiên các từ gần gốc.
@app.post("/api/ac/suggest")
def ac_suggest(req: SuggestReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    """Tìm tối đa 5 từ bắt đầu bằng `prefix`, ưu tiên từ gần gốc rồi đến thứ tự chữ cái.

    Trả thêm đường tìm và mã của tất cả nút khớp để giao diện tô sáng.
    Việc gõ tiền tố không làm thay đổi cấu trúc cây.
    """
    return session(x_session).ac.suggest(req.prefix)


# Thêm từ nếu chưa có rồi đưa từ được chọn về gốc để ưu tiên gợi ý lần sau.
@app.post("/api/ac/select")
def ac_select(req: SelectReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    """Đưa từ được chọn về gốc để ưu tiên từ đó trong các lần gợi ý tiếp theo.

    Nếu `word` chưa có trong từ điển, thêm từ trước khi đưa về gốc. Trường `inserted`
    cho biết từ có được thêm mới hay không. Trường `steps` mô tả các bước để giao diện vẽ.
    """
    ac = session(x_session).ac
    if not req.word.strip().isalpha():
        raise HTTPException(400, "Chỉ nhận từ gồm chữ cái.")
    # Kiểm tra bằng duyệt trung thứ tự, không gọi search() để không splay ngoài ý muốn.
    if ac.tree.size >= MAX_NODES and req.word.strip().lower() not in set(ac.tree.keys()):
        raise HTTPException(400, f"Từ điển tối đa {MAX_NODES} từ để còn vẽ được.")
    try:
        return ac.select(req.word)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


class WordsReq(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


# Thêm một hoặc nhiều từ vào từ điển và cho biết những từ nào đã có.
@app.post("/api/ac/add")
def ac_add(req: WordsReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    """Thêm một hoặc nhiều từ trong trường `text` vào từ điển của phiên.

    Phân cách các từ bằng khoảng trắng, xuống dòng, dấu phẩy hoặc dấu chấm phẩy.
    Mỗi từ được đưa về gốc theo thứ tự nhập, kể cả từ đã có. Kết quả tách riêng
    các từ mới (`added`) và các từ đã có (`existed`).
    """
    ac = session(x_session).ac
    try:
        return ac.add_words(parse_words(req.text), max_size=MAX_NODES)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


# Xoá một từ khỏi từ điển và trả về các bước nối lại hai cây con.
@app.post("/api/ac/delete")
def ac_delete(req: SelectReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    """Xoá một từ khỏi cây gợi ý và trả về các bước cập nhật cây.

    Trường `deleted` cho biết có xoá được từ hay không. Từ điển phải còn ít nhất một từ.
    """
    ac = session(x_session).ac
    try:
        words = parse_words(req.word)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    if len(words) != 1:
        raise HTTPException(400, "Mỗi lần xóa một từ.")
    if ac.tree.size <= 1:
        raise HTTPException(400, "Từ điển cần giữ lại ít nhất một từ.")
    return ac.delete_word(words[0])


# ---- mô phỏng mã trên chuỗi ngắn -------------------------------------------------------------
# Hai tab Nén và Giải nén tệp chạy trong trình duyệt bằng frontend/public/file-codec.js.
class EncodeReq(BaseModel):
    alphabet: str = Field("abcd", min_length=2, max_length=26)
    text: str = Field("aabcd", max_length=60)


class DecodeReq(BaseModel):
    alphabet: str = Field("abcd", min_length=2, max_length=26)
    bits: str = Field("00010101", max_length=400)


# Tạo cây mã và trả lỗi HTTP 400 nếu bảng chữ cái sai.
def _code_tree(alphabet: str) -> CodeTree:
    try:
        return CodeTree(list(alphabet))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


# Mã hoá chuỗi thành dãy bit và mô phỏng cách cây thay đổi sau mỗi ký tự.
@app.post("/api/code/encode")
def code_encode(req: EncodeReq) -> dict[str, Any]:
    """Mô phỏng mã hoá chuỗi `text` bằng cây mã dựng từ bảng chữ cái `alphabet`.

    Với mỗi ký tự, ghi 0 khi rẽ trái và 1 khi rẽ phải từ gốc đến lá, rồi đưa cha của lá
    về gốc. Trả về dãy `bits`, các bước mô phỏng và thống kê. Ví dụ `alphabet=abcd`
    và `text=aabcd` cho dãy bit `00010101`.
    """
    ct = _code_tree(req.alphabet)
    try:
        return ct.encode(req.text)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


# Đọc dãy bit để khôi phục chuỗi bằng cùng bảng chữ cái và quy tắc quay khi mã hoá.
@app.post("/api/code/decode")
def code_decode(req: DecodeReq) -> dict[str, Any]:
    """Khôi phục chuỗi `text` từ dãy `bits` và trả về các bước giải mã cùng thống kê.

    Dùng đúng thứ tự ký tự trong `alphabet` như khi mã hoá để dựng lại cây ban đầu.
    Mỗi lần đi đến lá, ghi ra ký tự và đưa cha của lá về gốc. Nếu dãy bit kết thúc
    giữa đường đi đến lá, API trả lỗi HTTP 400.
    """
    ct = _code_tree(req.alphabet)
    try:
        return ct.decode(req.bits)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


# ---- so sánh splay và BST thường ------------------------------------------------------------
class ScenarioReq(BaseModel):
    scenario: Literal["sequential", "working_set", "zipf", "uniform"] = "sequential"
    n: int = Field(31, ge=4, le=63)
    seed: int | None = 1


# Chạy cùng một kịch bản trên Splay Tree và BST thường để so sánh chi phí từng thao tác.
@app.post("/api/compare/run")
def compare_run(req: ScenarioReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    """So sánh Splay Tree và BST thường trên cùng một dãy thao tác chèn và tìm kiếm.

    Mỗi lần chạy tạo hai cây mới và chèn `n` khoá theo kịch bản `scenario`. Dùng `seed`
    để lặp lại thí nghiệm. Mỗi phần tử của `frames` chứa thao tác, khoá, thống kê,
    chiều cao và hình dạng hai cây sau thao tác. Giao diện dùng `log2n + 1` để vẽ
    đường tham chiếu trên biểu đồ số nút đã duyệt.
    """
    s = session(x_session)
    s.cmp_splay, s.cmp_bst = SplayTree(), SplayTree(self_adjust=False)
    ops = make_ops(req.scenario, req.n, random.Random(req.seed))

    frames: list[dict[str, Any]] = []
    for op, k in ops:
        row: dict[str, Any] = {"op": op, "key": k}
        for name, t in (("splay", s.cmp_splay), ("bst", s.cmp_bst)):
            res = getattr(t, op)(k)
            row[name] = {"stats": res["stats"], "height": res["height"],
                         "tree": t.state()["tree"]}
        frames.append(row)
    return {
        "description": SCENARIO_TEXT[req.scenario],
        "frames": frames,
        "log2n": math.log2(req.n),
    }


# Kiểm tra máy chủ có phản hồi để Docker theo dõi trạng thái ứng dụng.
@app.get("/api/health")
def health() -> dict[str, str]:
    """Trả về `{"status": "ok"}` để Docker kiểm tra API có phản hồi hay không."""
    return {"status": "ok"}


# ---- trang tĩnh ------------------------------------------------------------------------------
# Trình duyệt tải CSS, JavaScript và thư viện D3 qua các đường dẫn bắt đầu bằng /static/.
app.mount("/static", StaticFiles(directory=STATIC), name="static")


# Trả về trang chủ SplayLab khi trình duyệt truy cập đường dẫn gốc.
@app.get("/")
def index() -> FileResponse:
    """Trả về trang index.html để trình duyệt hiển thị giao diện chính của SplayLab."""
    return FileResponse(STATIC / "index.html")


# Chạy máy chủ SplayLab ở cổng 8000.
def main() -> None:
    import uvicorn

    uvicorn.run("splayviz.api:app", host="127.0.0.1", port=8000)
