import { archiveName, MAX_ARCHIVE, MAX_FILE } from "./file-codec.js";

// Định dạng số theo cách viết tiếng Việt.
const number = n => n.toLocaleString("vi-VN", { maximumFractionDigits: 2 });
// Hiển thị dung lượng theo byte, KiB hoặc MiB.
const size = n => n < 1024 ? n + " byte" :
  n < 1048576 ? number(n / 1024) + " KiB" : number(n / 1048576) + " MiB";

// Khởi tạo tab nén hoặc giải nén tệp và gắn các sự kiện.
function setupFiles(tab, decode) {
  const panel = document.querySelector(`#tab-${tab} .files-wrap`);
  panel.append(document.getElementById("file-controls").content.cloneNode(true));
  // Tìm phần tử theo tên lớp trong tab hiện tại.
  const el = name => panel.querySelector("." + name);
  document.getElementById("open-" + tab).onclick = () => document.querySelector(`[data-tab="${tab}"]`).click();

  const input = el("file-input");
  const drop = el("file-drop");
  const run = el("file-run");
  const save = el("file-save");
  const status = el("file-status");
  const progress = el("file-progress");
  const sizeHint = decode ? "TXT đã nén hoặc SPLAY · Tối đa 96 MiB" : "TXT, PDF hoặc DOCX · Tối đa 32 MiB";
  const label = decode ? "Giải nén và tải xuống" : "Nén và tải xuống";
  let file, worker;
  input.accept = decode ? ".txt,.splay" : ".txt,.pdf,.docx";
  run.textContent = label;
  el("file-size").textContent = sizeHint;
  el("file-heading").textContent = decode ? "Cách khôi phục tệp" : "Cách cây Splay nén tệp";
  el("file-explanation").textContent = decode
    ? "Đọc 0 để đi sang trái, 1 để đi sang phải. Khi đến lá, ghi lại byte và quay nút cha của lá về gốc. Lặp lại cho đến hết tệp."
    : "Từ gốc đến lá, ghi 0 khi rẽ trái, 1 khi rẽ phải. Sau mỗi byte, quay nút cha của lá về gốc. Với TXT, dãy bit được chuyển thành văn bản Base64.";
  el("file-example").textContent = decode
    ? "Bài tập_mahoa.txt → Bài tập.txt"
    : "Bài tập.txt → Bài tập_mahoa.txt";
  el("file-note").textContent = decode
    ? "SplayLab kiểm tra dữ liệu trước khi trả lại tên và nội dung gốc. Bạn cũng có thể giải nén các tệp .splay từ phiên bản trước."
    : "Với DOCX và PDF, SplayLab thử tách các khối nhị phân và chỉ nén phần cấu trúc. Ứng dụng chọn bản nhỏ hơn giữa cách này và nén toàn tệp.";

  drop.onclick = () => input.click();
  // Kiểm tra tệp vừa chọn và đặt lại ô chọn tệp.
  input.onchange = () => {
    if (input.files.length) select(input.files);
    input.value = "";
  };
  // Cho phép thả tệp và đánh dấu vùng thả.
  drop.ondragover = e => {
    e.preventDefault();
    if (!worker) drop.classList.add("drag");
  };
  drop.ondragleave = () => drop.classList.remove("drag");
  // Nhận tệp được thả khi bộ xử lý đang rảnh.
  drop.ondrop = e => {
    e.preventDefault();
    drop.classList.remove("drag");
    if (!worker) select(e.dataTransfer.files);
  };

  // Hiển thị thông báo trạng thái hoặc lỗi.
  function message(text, error = false) {
    status.classList.toggle("error", error);
    status.textContent = text;
  }

  // Kiểm tra tệp được chọn và cập nhật nút xử lý.
  function select(files) {
    if (save.hasAttribute("href")) URL.revokeObjectURL(save.href);
    save.removeAttribute("href");
    save.hidden = true;
    el("file-details").hidden = true;
    el("file-note").hidden = false;
    el("file-example").hidden = false;
    file = files.length === 1 ? files[0] : null;
    el("file-name").textContent = file ? file.name : "Kéo và thả tệp vào đây";
    el("file-size").textContent = file ? size(file.size) : sizeHint;
    el("file-browse").textContent = file ? "Đổi tệp" : "Chọn tệp";
    run.hidden = false;
    run.disabled = true;
    run.textContent = label;
    if (!file) return message("Vui lòng chọn từng tệp một.", true);
    if (file.size > (decode ? MAX_ARCHIVE : MAX_FILE)) {
      return message(`Tệp vượt giới hạn ${size(decode ? MAX_ARCHIVE : MAX_FILE)}.`, true);
    }
    if (decode && !/\.(txt|splay)$/i.test(file.name)) {
      return message("Hãy chọn tệp TXT hoặc SPLAY đã nén.", true);
    }
    try {
      message(decode ? "Giải nén sẽ khôi phục tên và định dạng gốc." :
        "Tên dự kiến: " + archiveName(file.name));
      run.disabled = false;
    } catch (e) {
      message(e.message, true);
    }
  }

  // Dừng worker và đặt lại các điều khiển xử lý.
  function finish() {
    worker?.terminate();
    worker = null;
    progress.hidden = true;
    drop.disabled = false;
    run.classList.remove("cancel");
    run.textContent = label;
  }

  // Hiển thị số liệu và tải tệp kết quả nếu có.
  function showResult({ data, name, mime, sample, bits, codedSize, archiveSize }) {
    const original = decode ? data.length : file.size;
    const archive = decode ? file.size : archiveSize;
    const delta = original - archive;
    const selective = codedSize < original;
    const difference = `${number(Math.abs(delta))} byte (${number(Math.abs(delta) * 8)} bit)`;
    if (decode) {
      const percent = number(Math.abs(delta) * 100 / archive);
      const change = delta === 0 ? "Dung lượng không đổi."
        : `${delta > 0 ? "Tăng" : "Giảm"} ${percent}% · ${difference}`;
      message(`Đã giải nén ${name}\nBản nén: ${number(archive)} byte · Sau giải nén: ${number(original)} byte\n${change}`);
    } else {
      const summary = data ? `Đã nén ${name}` : "Không xuất tệp vì bản nén không nhỏ hơn bản gốc.";
      const change = delta > 0
        ? `Tiết kiệm ${difference} · Giảm ${number(delta * 100 / original)}%`
        : "Tệp ngắn hoặc đã nén sẵn có thể tăng dung lượng khi thêm thông tin khôi phục.";
      message(`${summary}\nGốc: ${number(original)} byte · Bản nén: ${number(archive)} byte\n${change}`);
    }
    el("file-note").hidden = !decode && sample.length > 0;
    const action = decode ? "Giải nén" : "Nén";
    el("file-method").textContent = selective
      ? `${action} chọn lọc · Splay xử lý ${number(codedSize)} byte cấu trúc, giữ nguyên ${number(original - codedSize)} byte dữ liệu.`
      : `${action} toàn tệp bằng Splay Tree`;
    el("file-caption").textContent = selective ? "Mã Splay trong phần cấu trúc" : "Ví dụ mã Splay trong tệp";
    el("file-sample").replaceChildren();
    for (const { position, previous, byte, code } of sample) {
      const row = el("file-sample").insertRow();
      for (const value of [position, previous, byte, code]) row.insertCell().textContent = value;
    }
    // Lá ở độ sâu d thì cha của nó cần d - 1 phép quay để về gốc.
    el("file-stats").textContent = codedSize
      ? `${number(bits)} bit mã · ${number(bits / codedSize)} bit/byte đã xử lý · ${number(bits - codedSize)} phép quay`
      : "";
    el("file-details").hidden = !sample.length;
    el("file-example").hidden = !!sample.length;
    run.hidden = true;
    if (!data) return;
    save.download = name;
    save.href = URL.createObjectURL(new Blob([data], { type: mime }));
    save.hidden = false;
    save.click();
  }

  // Khởi động hoặc hủy tác vụ nén hay giải nén đang chạy.
  run.onclick = () => {
    if (worker) {
      finish();
      return message("Đã huỷ xử lý.");
    }
    drop.disabled = true;
    progress.value = 0;
    progress.hidden = false;
    run.textContent = "Huỷ xử lý";
    run.classList.add("cancel");
    message(decode ? "Đang kiểm tra và giải nén…" : "Đang nén…");
    try {
      worker = new Worker(new URL("./file-worker.js", import.meta.url), { type: "module" });
      // Cập nhật tiến độ hoặc hiển thị kết quả từ worker.
      worker.onmessage = ({ data }) => {
        if (data.fraction !== undefined) {
          progress.value = data.fraction;
          return;
        }
        finish();
        if (data.error) message(data.error, true);
        else showResult(data.result);
      };
      // Đặt lại giao diện và báo lỗi khi worker gặp sự cố.
      worker.onerror = () => {
        finish();
        message("Không thể xử lý tệp. Hãy tải lại trang và thử lại.", true);
      };
      worker.postMessage({ file, decode });
    } catch {
      finish();
      message("Không thể khởi động bộ nén trên trình duyệt này.", true);
    }
  };
}

setupFiles("compress", false);
setupFiles("decompress", true);
