# SplayLab

SplayLab là ứng dụng web trực quan hoá **Splay tree** (Lecture 4), bám sát nội dung slide: mọi thao tác
được server ghi lại thành từng bước (Zig / Zig-Zig / Zig-Zag, tách, nối…) và trình duyệt phát
lại bằng animation, kèm số slide tương ứng.

## Chạy bằng Docker (khuyên dùng)

Chỉ cần Docker, không cần cài Python.

```bash
docker compose up                     # build (nếu có thay đổi) và chạy → http://localhost:8000
docker compose up -d                  # như trên nhưng chạy nền
docker compose ps                     # xem trạng thái (healthy là ổn)
docker compose logs -f app            # xem log
docker compose down                   # dừng và xoá container

docker compose run --rm test          # chạy 33 test trong container
docker compose run --rm experiment    # chạy lại thực nghiệm, ghi vào ./report
SPLAYLAB_PORT=9000 docker compose up   # đổi cổng nếu 8000 đang bận
```

App chỉ mở trên máy này (`127.0.0.1`). Dừng bằng Ctrl+C (khi chạy không có `-d`) hoặc `docker compose down`.

## Chạy trực tiếp bằng Python

```bash
make install       # tạo .venv và cài đặt
make run           # http://localhost:8000
make test          # pytest + hypothesis
make experiment    # bảng + biểu đồ thực nghiệm (report/tables, report/figures)
```

Trong khung vẽ: lăn chuột để phóng to, kéo để di chuyển, nhấp đúp để về khung nhìn ban đầu.

## Dùng để làm gì

- **Học / ôn bài:** tự thử Zig, Zig-Zig, Zig-Zag, tìm, chèn, xóa và xem cây đổi hình sau từng phép quay.
- **Minh hoạ bài giảng:** có sẵn ví dụ của slide (xóa 8 — slide 13, nén "aabcd" — slide 16).
- **Thấy ứng dụng thực tế:** gợi ý từ theo lịch sử dùng (thêm / xóa từ được), nén dữ liệu.
- **Thí nghiệm:** so sánh splay tree với cây nhị phân thường trên nhiều kiểu truy cập.

Lần đầu mở app có cửa sổ **Hướng dẫn**; mở lại bằng nút **? Hướng dẫn** ở góc phải.

## Bốn tab

| Tab | Nội dung | Slide |
|---|---|---|
| Sân chơi Splay | Tìm / chèn / xóa trên cây số nguyên, xem từng phép quay; có sẵn cây ví dụ "Xóa 8" | 4–13 |
| Autocomplete | Gợi ý từ theo tiền tố; từ được chọn được splay về gốc nên từ dùng gần đây lên đầu; thêm / xóa từ trong từ điển | 8, 11, 12 |
| Nén dữ liệu | Nén / giải nén xâu bằng cây mã có chữ cái ở lá, splay nút cha của lá sau mỗi ký tự | 14–18 |
| So sánh với BST | Cùng một dãy thao tác trên splay tree và BST thường; biểu đồ chi phí từng thao tác | — |

## Giải thuật nằm ở đâu

| Slide | Nội dung | Mã nguồn |
|---|---|---|
| 5 | Zig / Zag | `src/splayviz/core.py` – `SplayCore._splay` (nhánh `g is None`) |
| 6 | Zig-Zig / Zag-Zag: quay P quanh G trước, rồi X quanh P | `SplayCore._splay` |
| 7 | Zig-Zag / Zag-Zig: quay X quanh P, rồi X quanh G | `SplayCore._splay` |
| 8 | Tìm kiếm: splay nút tìm thấy, hoặc nút cuối trên đường tìm | `src/splayviz/tree.py` – `SplayTree.search` |
| 11 | Chèn như BST, bước 2 (option) splay nút mới / nút trùng khoá | `SplayTree.insert(key, splay=...)` |
| 12–13 | Xóa: splay, tách L / delete_node / R, splay nút phải cùng của L, nối R | `SplayTree.delete` |
| 12 | Xóa cách 1 (như BST) — dùng cho cây so sánh | `SplayTree._delete_bst` |
| 14–18 | Nén / giải nén bằng splay | `src/splayviz/compression.py` – `CodeTree` |

Quy ước tên phép quay theo slide 13: "zig" = X là con trái của cha, "zag" = X là con phải;
bước đôi ghép vị trí của X rồi của P (X phải của P, P trái của G → Zag-Zig).

Các test tái hiện đúng ví dụ trong slide (`tests/test_tree.py::test_delete_8_matches_slide13`,
`tests/test_compression.py::test_slide_example_aabcd`), và kiểm tra ngẫu nhiên so với `set` của
Python sau mỗi thao tác.

## Cấu trúc

```
src/splayviz/
  core.py          nút, phép quay, splay bottom-up, ghi bước, chụp cây
  tree.py          SplayTree: search / insert / delete (+ chế độ BST thường)
  compression.py   CodeTree: encode / decode
  autocomplete.py  từ điển trên SplayTree
  api.py           FastAPI, giữ trạng thái theo phiên trình duyệt
  static/          index.html, app.js (D3), style.css, vendor/d3.min.js
tests/
```
