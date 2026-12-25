# Hướng dẫn viết và trình bày bài tập lớn Splay Tree

**Đề tài**  
Nghiên cứu cấu trúc dữ liệu Splay Tree và xây dựng chương trình mô phỏng các thuật toán

Dùng [Lecture 4 – Splay Tree](../giao_trinh/Lecture%204-%20SplayTree.pptx) làm trục lý thuyết. Dùng [SplayLab](../README.md) để xác minh từng ví dụ và đo chi phí. Bản Word đi kèm là [Báo cáo Splay Tree](Bao_cao_Splay_Tree_tung_buoc.docx). Các đường dẫn tương đối trong hướng dẫn này xuất phát từ thư mục `bao_cao_btl/`.

## 1. Khung báo cáo và phân bổ nội dung

| Phần | Dung lượng dự kiến | Câu hỏi cần trả lời |
|---|---:|---|
| Bìa, mục lục, danh mục hình và lời mở đầu | 4 trang | Tại sao cần thay đổi hình cây theo lịch sử truy cập? |
| Chương 1. Tổng quan | 3 trang | BST suy biến ra sao? Splay bảo đảm điều gì cho cả dãy thao tác? |
| Chương 2. Các phép quay | 4 trang | Khi nào nâng X, khi nào phải nâng P trước? |
| Chương 3. Tìm kiếm, chèn, xóa | 8 trang | Khóa, liên kết và nút gốc thay đổi thế nào sau từng bước? |
| Chương 4. Nén và giải nén | 6 trang | Tại sao hai ký tự có thể phát cùng đoạn bit ở hai thời điểm? |
| Chương 5. Chương trình SplayLab | 5 trang | Từ thao tác trên màn hình đến thuật toán và trạng thái trả về diễn ra thế nào? |
| Chương 6. Thực nghiệm | 3 trang | Dãy truy cập nào có lợi cho Splay Tree? Khi nào tệp có thể lớn hơn? |
| Kết luận, tài liệu tham khảo và phụ lục | 2 trang | Điều gì đã kiểm chứng? Người khác làm thế nào để chạy lại? |

### Quy trình cho từng thuật toán

1. Nêu đầu vào, đầu ra, cây khởi tạo và điều kiện đặc biệt.
2. Giải thích quy tắc lựa chọn nút X rồi viết mã giả. Tách mã giả khỏi đoạn Python trích dẫn.
3. Đánh số các trạng thái S0, S1, … Lưu S0 trước khi thay đổi liên kết. Với bước đôi, lưu cả trạng thái sau lần quay đầu.
4. Chú thích mỗi hình bằng hướng quay, tâm quay và nút được nâng. Giữ vị trí ngang theo thứ tự duyệt trung thứ tự. Tô đậm nút được nâng và chỉ rõ cây con chuyển chỗ.
5. Tổng hợp đường đi, số nút duyệt, số phép quay, gốc mới hoặc bit đầu ra. Nêu đại lượng nào được tính.
6. Kiểm tra bất biến, phân tích chi phí, liên hệ hàm triển khai và nêu một trường hợp biên.

## 2. Chương 1 và 2 – Từ BST tới Splay

Đối chiếu slide 3–7 với [core.py](../backend/splayviz/core.py). Vẽ cùng một tập khóa theo hai thứ tự chèn để thấy chiều cao khác nhau. Phân biệt độ sâu tính từ gốc, chiều cao tính theo cạnh và kích thước cây con. Giải thích vì sao quay tại P không làm đảo trật tự khóa. Với X là con trái của P, cây con phải cũ của X trở thành cây con trái mới của P.

Đặt X là nút cần nâng, P là cha và G là ông. Tên bước đôi trong SplayLab đọc theo vị trí X so với P trước, rồi P so với G. “Quay phải tại P” nghĩa là nâng con trái của P.

| Trường hợp | Điều kiện | Lần quay thứ nhất | Lần quay thứ hai |
|---|---|---|---|
| Zig | X trái, P là gốc | Phải tại P | — |
| Zag | X phải, P là gốc | Trái tại P | — |
| Zig-Zig | X trái, P trái | Phải tại G | Phải tại P |
| Zag-Zag | X phải, P phải | Trái tại G | Trái tại P |
| Zig-Zag | X trái, P phải | Phải tại P | Trái tại G |
| Zag-Zig | X phải, P trái | Trái tại P | Phải tại G |

**Lưu ý khi lấy hình.** Trong `_splay`, một bước đôi gọi `_rotate_up` hai lần rồi mới ghi một bản ghi `Step`. Nếu chỉ chụp trình phát, bạn sẽ thiếu trạng thái giữa hai lần xoay. Dùng đoạn mã ở phụ lục Word để theo dõi từng lần quay mà vẫn giữ nguyên mã nguồn dự án.

## 3. Chương 3 – Ba thao tác trên khóa

Dùng [tree.py](../backend/splayviz/tree.py) và [test_tree.py](../backend/tests/test_tree.py). Mỗi ví dụ chính bắt đầu bằng một đối tượng mới. Gọi `build(keys)` để dựng đúng hình cây. Trên giao diện, chọn cây rỗng rồi bỏ chọn **Splay sau khi chèn** khi nhập lần lượt các khóa ban đầu. Bật lại tùy chọn trước ví dụ chèn 60.

### 3.1. Tìm kiếm – slide 8–10

Dựng `[9, 8, 7, 2, 3, 4, 5]`, tìm 5. Các cây con T1–T8 của slide được xem là rỗng để tập trung vào đường tìm. Vẽ bảy trạng thái gồm cây đầu và sáu lần xoay.

| Lần | Bước | Quay tại | Nút được nâng |
|---:|---|---|---:|
| 1 | Zag-Zag | Trái tại 3 | 4 |
| 2 | Zag-Zag | Trái tại 4 | 5 |
| 3 | Zag-Zig | Trái tại 2 | 5 |
| 4 | Zag-Zig | Phải tại 7 | 5 |
| 5 | Zig-Zig | Phải tại 9 | 8 |
| 6 | Zig-Zig | Phải tại 8 | 5 |

Tìm lại 5 và đối chiếu số nút duyệt từ 7 xuống 1. Với ca tìm hụt, dựng `[50, 30, 70, 20, 40]`, tìm 35. Phải trả về `found=False`, gốc mới là 40. Tìm lại 35 lần nữa để thấy gốc chuyển sang 30.

### 3.2. Chèn – slide 11

- Dựng `[50, 30, 70]`. Gắn 60 làm con trái của 70, quay phải tại 70 rồi quay trái tại 50. Nêu vì sao đây là Zig-Zag.
- Trên cây vừa thu được, chèn lại 30. Quay phải tại 60 rồi quay phải tại 50. Kết quả có gốc 30, bốn khóa và `inserted=False`.
- Dựng lại cây ban đầu để thử `insert(60, splay=False)`. So sánh gốc 50 với gốc 60 khi bật splay.

### 3.3. Xóa – slide 12–13

Dựng `[10, 5, 15, 2, 8, 13, 20, 6, 9]` hoặc chọn **Ví dụ slide 13 (xóa 8)**.

1. Tìm theo 10 → 5 → 8. Quay trái tại 5 rồi quay phải tại 10.
2. Cô lập 8 và tách L gốc 5, R gốc 10. Kiểm tra con trỏ cha ở hai gốc.
3. Tìm nút phải cùng của L là 6. Quay trái tại 5.
4. Gắn R làm con phải của 6. Loại 8 và giảm số nút còn tám.
5. Kiểm tra dãy trung thứ tự `2, 5, 6, 9, 10, 13, 15, 20`. Dùng `SplayTree(self_adjust=False)` trên cây ban đầu để so sánh với xóa BST bằng nút kế nhiệm 9.

Trình bày thêm ca cây rỗng, khóa không tồn tại, chỉ có một nút và thiếu một trong hai cây con.

## 4. Chương 4 – Hai thuật toán trên cây mã

Đối chiếu slide 14–18 với [compression.py](../backend/splayviz/compression.py) và [test_compression.py](../backend/tests/test_compression.py). Đặt R là gốc ban đầu, P là cha của a và b, Q là cha của c và d. Nút trong chỉ mang nhãn để thuyết minh. Cạnh trái là 0, cạnh phải là 1.

### 4.1. Nén

Với `Σ = [a,b,c,d]`, đọc chuỗi `aabcd`. Ghi mã **trước** khi đưa cha của lá lên gốc. Mỗi dòng dưới đây tương ứng với một hình trước và sau cập nhật.

| Ký tự | Đường đi | Bit | Thay đổi sau khi phát | Gốc mới |
|---|---|---|---|---|
| a đầu | R → P → a | 00 | Quay phải tại R | P |
| a sau | P → a | 0 | Giữ nguyên | P |
| b | P → R → b | 10 | Quay trái tại P | R |
| c | R → Q → c | 10 | Quay trái tại R | Q |
| d | Q → d | 1 | Giữ nguyên | Q |

Ghép `00 0 10 10 1` thành `00010101`. Hai bên cùng biết bảng chữ cái và cách khởi tạo. So sánh 8 bit với 10 bit của mã cố định cho năm ký tự, chưa tính thông tin lưu tệp.

### 4.2. Giải nén

Dựng **cây mới** theo thứ tự abcd. Người giải mã chỉ nhận chuỗi bit liên tục, không nhận sẵn các dấu cách. Vẽ đường đọc từ gốc hiện tại đến lá. Tới lá mới ghi ký tự và cập nhật cây.

| Vị trí bit | Đoạn tiêu thụ | Kết quả | Phép quay |
|---|---|---|---|
| 1–2 | 00 | a | Phải tại R |
| 3 | 0 | aa | Không quay |
| 4–5 | 10 | aab | Trái tại P |
| 6–7 | 10 | aabc | Trái tại R |
| 8 | 1 | aabcd | Không quay |

Giải thích vì sao đường 10 lần lượt dẫn tới b và c. Thử dãy bị cắt giữa một mã và ký tự ngoài bảng chữ cái. Phân biệt lỗi kết thúc trong nút trong với việc bị mất cả một ký tự cuối.

### 4.3. Mở rộng ra tệp

Đọc [file-codec.js](../frontend/public/file-codec.js) và [file-sections.js](../frontend/public/file-sections.js). Mô tả cây 256 lá, chọn cây theo byte trước, SPLY v1, v2, Base64 cho TXT và kiểm tra CRC32. Khi đánh giá, tính kích thước gói hoàn chỉnh và so sánh từng byte sau giải nén.

## 5. Chương 5 – Hướng dẫn chạy và ghi hình

Chạy tại thư mục gốc dự án với Python từ 3.11. Dùng Node.js từ 22.7 để chạy kiểm thử trình duyệt.

```sh
make install
make run
```

Mở <http://localhost:8000>. Nếu dùng Docker, chạy `docker compose up` thay cho hai lệnh trên.

| Màn hình | Thao tác nên ghi lại | Điểm cần giải thích |
|---|---|---|
| Sân chơi Splay | Dựng cây slide 13, xóa 8, dừng ở bước tách | Ba cây trong cùng khung và cách nối lại |
| Autocomplete | Gõ sp, chọn split, gõ lại sp | Chọn từ mới làm thay đổi gốc |
| Mô phỏng mã | Nén aabcd rồi giải nén 00010101 | Đối chiếu từng lần phát mã và chạm lá |
| Nén, Giải nén | Dùng tệp TXT có nội dung lặp | Phân biệt số bit mã và kích thước tải xuống |
| So sánh với BST | Chọn tuần tự, sau đó ngẫu nhiên đều | Giữ cùng kích thước và tập thao tác cho hai cây |

Vẽ luồng `frontend/public/app.js → backend/splayviz/api.py → tree.py hoặc compression.py → core.py`. Đánh dấu riêng luồng xử lý tệp bằng Web Worker trong trình duyệt. Không mô tả việc tải tệp lên máy chủ.

## 6. Chương 6 – Thực nghiệm và kiểm tra trước khi nộp

Mở cửa sổ dòng lệnh khác ở thư mục gốc sau khi cài đặt môi trường.

```sh
make test
make test-frontend
.venv/bin/python -m pip install -e '.[report]'
make experiment
```

- Đọc [experiment.py](../backend/scripts/experiment.py) và `report/tables/results.md`. Có bốn kịch bản và ba kích thước 31, 255, 1.023.
- Báo cáo riêng số nút mỗi lần tìm và số lần quay trên mỗi thao tác. Các đại lượng này không đo thời gian chạy.
- Mỗi phép đo nén dùng công thức `100 × (số byte gốc − số byte gói) / số byte gốc` khi tệp gốc khác rỗng. Âm nghĩa là tăng kích thước.
- Trình bày cả trường hợp Splay Tree kém hơn BST. Chỉ kết luận trong phạm vi đã đo.

### Danh sách kiểm tra

- [ ] Điền họ tên, mã số, lớp và giảng viên trên bìa.
- [ ] Kiểm tra đủ sáu kiểu quay và từng hình trung gian.
- [ ] Đối chiếu năm ví dụ chính với các hàm và ca kiểm thử tương ứng.
- [ ] Phân biệt nút mang khóa trong BST và nút cha của lá trong cây mã.
- [ ] Kiểm tra liên kết mục lục, danh mục hình, số trang sau khi sửa Word. Cập nhật trường bằng F9 nếu cần.
- [ ] Chuẩn bị giải thích ví dụ xóa 8, hai mã 10 và một kết quả thực nghiệm trái với kỳ vọng.

### Tài liệu đối chiếu

1. Multicampus, *Lecture 4 – Splay Tree*, slide 3–18, tài liệu học phần.
2. D. D. Sleator và R. E. Tarjan, [Self-Adjusting Binary Search Trees](https://www.cs.cmu.edu/~sleator/papers/Self-Adjusting.htm), 1985.
3. MIT, [Splay Trees, mục 3.2 về bổ đề truy cập](https://courses.csail.mit.edu/6.854/21/Notes/n03-splay.html).
4. Mã nguồn, các ca kiểm thử và tài liệu chạy dự án SplayLab trong kho này.
