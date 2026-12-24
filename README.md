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

Chạy các lệnh từ thư mục gốc của dự án với Python 3.11 trở lên. Nếu máy dùng Python 3.10
làm mặc định và đã có Python 3.14, dùng `make install PYTHON=python3.14` để tạo môi trường mới.
Sau khi chuyển từ cấu trúc thư mục cũ, chạy lại `make install` một lần để cập nhật đường dẫn.

```bash
make install       # tạo .venv và cài đặt
make run           # http://localhost:8000
make test          # kiểm thử backend với pytest và Hypothesis
make test-frontend # kiểm thử bộ nén, cần Node.js 22.7+
make lint          # kiểm tra mã Python với Ruff
```

Để tạo bảng và biểu đồ thực nghiệm, cài thêm nhóm thư viện báo cáo.

```bash
.venv/bin/python -m pip install -e '.[report]'
make experiment    # report/tables và report/figures
```

Trong khung vẽ: lăn chuột để phóng to, kéo để di chuyển, nhấp đúp để về khung nhìn ban đầu.

## Dùng để làm gì

- **Học / ôn bài:** tự thử Zig, Zig-Zig, Zig-Zag, tìm, chèn, xóa và xem cây đổi hình sau từng phép quay.
- **Minh hoạ bài giảng:** có sẵn ví dụ của slide (xóa 8 — slide 13, nén "aabcd" — slide 16).
- **Thấy ứng dụng thực tế:** gợi ý từ theo lịch sử dùng (thêm / xóa từ được), nén dữ liệu.
- **Thí nghiệm:** so sánh splay tree với cây nhị phân thường trên nhiều kiểu truy cập.

Lần đầu mở app có cửa sổ **Hướng dẫn**; mở lại bằng nút **? Hướng dẫn** ở góc phải.

## Các tab

| Tab | Nội dung | Slide |
|---|---|---|
| Sân chơi Splay | Tìm / chèn / xóa trên cây số nguyên, xem từng phép quay; có sẵn cây ví dụ "Xóa 8" | 4–13 |
| Autocomplete | Gợi ý từ theo tiền tố; từ được chọn được splay về gốc nên từ dùng gần đây lên đầu; thêm / xóa từ trong từ điển | 8, 11, 12 |
| Mô phỏng mã | Nén / giải nén xâu bằng cây mã có chữ cái ở lá, splay nút cha của lá sau mỗi ký tự | 14–18 |
| Nén | Nén TXT thành `_mahoa.txt`, PDF và DOCX thành `_mahoa.splay` | 14–18 (mở rộng) |
| Giải nén | Khôi phục đúng tên, định dạng và nội dung của tệp gốc | 14–18 (mở rộng) |
| So sánh với BST | Cùng một dãy thao tác trên splay tree và BST thường; biểu đồ chi phí từng thao tác | — |

## Nén và giải nén tệp

1. Ở tab **Nén**, chọn hoặc thả một tệp TXT, PDF hoặc DOCX (tối đa 32 MiB).
2. Bấm **Nén và tải xuống**. Ví dụ, `Bài tập.txt` tạo ra `Bài tập_mahoa.txt`.
   SplayLab chỉ tải xuống khi bản nén nhỏ hơn bản gốc. Nếu tệp không giảm dung lượng,
   ứng dụng hiển thị kết quả so sánh và không tạo liên kết tải xuống.
3. Ở tab **Giải nén**, chọn `Bài tập_mahoa.txt` rồi bấm **Giải nén và tải xuống** để lấy lại
   `Bài tập.txt`. Tab này cũng nhận tệp `.splay` của PDF, DOCX và các bản nén cũ (tối đa 96 MiB).
   Trình duyệt có thể thêm số vào tên khi thư mục tải xuống đã có tệp trùng tên.

Trình duyệt xử lý toàn bộ byte trong một Web Worker, giữ nguyên cả văn bản, hình ảnh, kiểu chữ
và bố cục khi khôi phục. Dữ liệu tệp không được gửi lên máy chủ. Tệp nhỏ hoặc đã nén sẵn
có thể lớn hơn sau khi nén. Mã Splay là cách biểu diễn dữ liệu để nén, không có tác dụng bảo mật.

### Thuật toán dùng cho tệp

- Mỗi cây ban đầu có 256 lá ứng với các giá trị byte từ 0 đến 255. Dùng cây số 0 cho byte đầu
  tiên. Sau đó, giá trị của byte vừa xử lý chọn cây cho byte kế tiếp. Cách này giúp cây học
  những cặp byte thường xuất hiện cùng nhau.
- Ghi đường từ gốc đến lá (trái 0, phải 1), rồi splay **cha của lá** về gốc như ở tab
  **Mô phỏng mã**. Mã dài `d` bit tương ứng với `d - 1` phép quay. Bảng kết quả hiển thị
  tối đa ba byte đầu và ba ví dụ tiếp theo có mã ngắn hơn 8 bit.
- Bộ giải nén dựng cùng các cây ban đầu, đọc đến lá, xuất byte rồi thực hiện các phép quay
  giống hệt bên nén. Không cần lưu hay gửi bảng mã riêng.
- Tệp SPLY phiên bản 1 lưu tên gốc UTF-8, số byte gốc, số bit mã, dãy bit đóng gói và CRC32
  để phát hiện tệp hỏng. Với TXT, SplayLab chuyển dữ liệu này sang Base64 và thêm tiền tố
  `SPLY:` để tệp nén mở được bằng trình soạn thảo văn bản. Tab **Giải nén** đọc lại chuỗi
  này trước khi giải mã Splay. Dung lượng hiển thị tính cả phần thông tin bổ sung và Base64.

### Nén chọn lọc cho DOCX và PDF

SplayLab thử nén toàn tệp bằng Splay Tree (SPLY v1). Khi có thể tách các khối dữ liệu,
ứng dụng thử thêm cách nén chọn lọc (SPLY v2). Cả hai cách đều dùng Splay Tree làm
thuật toán nén duy nhất.

- **DOCX** lưu các thành phần trong gói ZIP. SplayLab gom các tiêu đề và thư mục trung tâm
  để nén bằng Splay Tree. Dữ liệu từng mục được giữ nguyên. Bộ giải nén đọc kích thước
  trong tiêu đề để ghép các mục về đúng chỗ. Nếu thiếu kích thước, ứng dụng dùng v1.
- **PDF** có thể chứa các luồng dữ liệu đã nén. SplayLab tìm các vùng giữa `stream` và
  `endstream` dài ít nhất 128 byte, giữ nguyên các vùng đó cùng vị trí và độ dài,
  rồi dùng Splay Tree nén phần còn lại.
- **Chọn kết quả** bằng cách so sánh số byte thực tế của hai bản, kể cả thông tin
  để ghép lại tệp. Cả hai phiên bản đều dùng CRC32 để kiểm tra trước khi giải nén.
  Tab Giải nén vẫn đọc được các tệp SPLY v1 cũ.
- **Đọc thống kê** bằng cách phân biệt số bit mã Splay của phần đã xử lý với số bit
  tiết kiệm trên toàn tệp. Số bit tiết kiệm bằng 8 lần chênh lệch số byte giữa
  tệp gốc và bản nén hoàn chỉnh. Các khối giữ nguyên không phát sinh phép quay.

Mã nguồn nằm trong `frontend/public/`. Tệp `file-sections.js` tách và ghép các khối,
`file-codec.js` thực hiện nén và giải nén, `file-worker.js` chạy nền và `file-ui.js` hiển thị kết quả.
Chạy kiểm thử bộ nén bằng `make test-frontend` (Node.js 22.7+).
Chỉ cần trình duyệt hiện đại để sử dụng tính năng này trên SplayLab.

## Giải thuật nằm ở đâu

| Slide | Nội dung | Mã nguồn |
|---|---|---|
| 5 | Zig / Zag | `backend/splayviz/core.py` – `SplayCore._splay` (nhánh `g is None`) |
| 6 | Zig-Zig / Zag-Zag: quay P quanh G trước, rồi X quanh P | `SplayCore._splay` |
| 7 | Zig-Zag / Zag-Zig: quay X quanh P, rồi X quanh G | `SplayCore._splay` |
| 8 | Tìm kiếm: splay nút tìm thấy, hoặc nút cuối trên đường tìm | `backend/splayviz/tree.py` – `SplayTree.search` |
| 11 | Chèn như BST, bước 2 (option) splay nút mới / nút trùng khoá | `SplayTree.insert(key, splay=...)` |
| 12–13 | Xóa: splay, tách L / delete_node / R, splay nút phải cùng của L, nối R | `SplayTree.delete` |
| 12 | Xóa cách 1 (như BST) — dùng cho cây so sánh | `SplayTree._delete_bst` |
| 14–18 | Nén / giải nén bằng splay | `backend/splayviz/compression.py` – `CodeTree` |

Quy ước tên phép quay theo slide 13: "zig" = X là con trái của cha, "zag" = X là con phải;
bước đôi ghép vị trí của X rồi của P (X phải của P, P trái của G → Zag-Zig).

Các test tái hiện đúng ví dụ trong slide (`backend/tests/test_tree.py::test_delete_8_matches_slide13`,
`backend/tests/test_compression.py::test_slide_example_aabcd`), và kiểm tra ngẫu nhiên so với `set` của
Python sau mỗi thao tác.

## Cấu trúc

```text
frontend/
  public/
    index.html            Giao diện các tab
    style.css             Kiểu hiển thị
    app.js                Mô phỏng và gọi API
    file-*.js             Nén và giải nén trong trình duyệt
    vendor/d3.min.js      Thư viện D3
  tests/                  Kiểm thử JavaScript
backend/
  splayviz/
    api.py                FastAPI và trạng thái phiên
    core.py               Nút, phép quay và các bước mô phỏng
    tree.py               Cây Splay và BST
    compression.py        Mô phỏng mã hoá và giải mã
    autocomplete.py       Gợi ý từ
    scenarios.py          Kịch bản so sánh
  tests/                  Kiểm thử Python
  scripts/experiment.py   Thực nghiệm cho báo cáo
pyproject.toml            Thư viện Python và cấu hình đóng gói
Makefile                  Lệnh chạy, kiểm thử và thực nghiệm
Dockerfile                Cấu hình dựng ảnh Docker
docker-compose.yml        Dịch vụ ứng dụng, kiểm thử và thực nghiệm
```

FastAPI phục vụ `frontend/public/index.html` tại `/`, các tài nguyên giao diện tại
`/static/` và API tại `/api/`. Chỉ cần chạy `make run` để sử dụng cả hai phần.
Khi đóng gói, setuptools đưa nội dung `frontend/public/` vào `splayviz/static/`
trong gói Python. Thư mục kiểm thử frontend không được phục vụ qua HTTP.
