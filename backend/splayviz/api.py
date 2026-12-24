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
    def __init__(self) -> None:
        self.tree = SplayTree()
        self.ac = Autocomplete()
        self.cmp_splay = SplayTree()
        self.cmp_bst = SplayTree(self_adjust=False)


_sessions: dict[str, Session] = {}


def session(sid: str | None) -> Session:
    key = sid or "default"
    if key not in _sessions:
        if len(_sessions) > 200:
            _sessions.clear()
        _sessions[key] = Session()
    return _sessions[key]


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


@app.post("/api/tree/reset")
def tree_reset(req: ResetReq, x_session: str | None = Header(None)) -> dict[str, Any]:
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


@app.get("/api/tree/state")
def tree_state(x_session: str | None = Header(None)) -> dict[str, Any]:
    return session(x_session).tree.state()


@app.post("/api/tree/op")
def tree_op(req: OpReq, x_session: str | None = Header(None)) -> dict[str, Any]:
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


@app.post("/api/ac/reset")
def ac_reset(x_session: str | None = Header(None)) -> dict[str, Any]:
    s = session(x_session)
    s.ac = Autocomplete()
    return s.ac.state()


@app.get("/api/ac/state")
def ac_state(x_session: str | None = Header(None)) -> dict[str, Any]:
    return session(x_session).ac.state()


@app.post("/api/ac/suggest")
def ac_suggest(req: SuggestReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    return session(x_session).ac.suggest(req.prefix)


@app.post("/api/ac/select")
def ac_select(req: SelectReq, x_session: str | None = Header(None)) -> dict[str, Any]:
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


@app.post("/api/ac/add")
def ac_add(req: WordsReq, x_session: str | None = Header(None)) -> dict[str, Any]:
    ac = session(x_session).ac
    try:
        return ac.add_words(parse_words(req.text), max_size=MAX_NODES)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/ac/delete")
def ac_delete(req: SelectReq, x_session: str | None = Header(None)) -> dict[str, Any]:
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


# ---- nén dữ liệu -----------------------------------------------------------------------------
class EncodeReq(BaseModel):
    alphabet: str = Field("abcd", min_length=2, max_length=26)
    text: str = Field("aabcd", max_length=60)


class DecodeReq(BaseModel):
    alphabet: str = Field("abcd", min_length=2, max_length=26)
    bits: str = Field("00010101", max_length=400)


def _code_tree(alphabet: str) -> CodeTree:
    try:
        return CodeTree(list(alphabet))
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/code/encode")
def code_encode(req: EncodeReq) -> dict[str, Any]:
    ct = _code_tree(req.alphabet)
    try:
        return ct.encode(req.text)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.post("/api/code/decode")
def code_decode(req: DecodeReq) -> dict[str, Any]:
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



@app.post("/api/compare/run")
def compare_run(req: ScenarioReq, x_session: str | None = Header(None)) -> dict[str, Any]:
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


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# ---- trang tĩnh ------------------------------------------------------------------------------
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


def main() -> None:
    import uvicorn

    uvicorn.run("splayviz.api:app", host="127.0.0.1", port=8000)
