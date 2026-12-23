Mình đã thực hiện lần lượt các câu lệnh sau trong Terminal trên máy bạn.

### 1. Di chuyển vào thư mục dự án

```bash
cd /Users/huynhhv/rn/splay-lab-dsa
```

### 2. Kiểm tra phiên bản Python

```bash
python3 --version
pyenv versions
ls -l /opt/homebrew/bin/python*
```

Máy bạn đang dùng Python 3.10.22 mặc định, nhưng có sẵn Python 3.14 do Homebrew cài đặt.

### 3. Tạo môi trường ảo bằng Python 3.14

```bash
python3.14 -m venv .venv
```

### 4. Cài đặt các thư viện cần thiết

```bash
.venv/bin/python -m pip install -e '.[dev]'
```

Lệnh này đọc cấu hình từ `pyproject.toml` và cài FastAPI, Uvicorn, Pytest cùng các thư viện liên quan.

### 5. Khởi chạy ứng dụng

```bash
make run
```

Lệnh này tương đương với:

```bash
.venv/bin/python -m uvicorn splayviz.api:app --reload --port 8000
```

### 6. Kiểm tra ứng dụng hoạt động

```bash
curl -fsS http://127.0.0.1:8000/ | grep '<title>'
```

### Tóm tắt các lệnh cần chạy

**Lần đầu tiên**, tại thư mục gốc dự án:

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
make run
```

**Những lần tiếp theo**, chỉ cần:

```bash
make run
```

Sau đó truy cập **http://localhost:8000**.

Bạn không cần chạy `source .venv/bin/activate` vì `Makefile` đã sử dụng trực tiếp Python trong `.venv`.
