"use strict";

// ============================================================================
// Gọi API (mỗi tab trình duyệt có một phiên riêng trên server)
// ============================================================================
// Lấy hoặc tạo mã phiên trình duyệt cho các yêu cầu API.
const SID = (() => {
  let s = localStorage.getItem("splayviz-sid");
  if (!s) {
    s = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2));
    localStorage.setItem("splayviz-sid", s);
  }
  return s;
})();

// Gọi API kèm mã phiên và hiển thị lỗi từ máy chủ.
async function api(path, body) {
  const opt = { headers: { "X-Session": SID } };
  if (body !== undefined) {
    opt.method = "POST";
    opt.headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(body);
  }
  const r = await fetch(path, opt);
  const data = await r.json();
  if (!r.ok) {
    const msg = typeof data.detail === "string" ? data.detail : "Dữ liệu không hợp lệ.";
    toast(msg);
    throw new Error(msg);
  }
  return data;
}

let toastTimer = null;
// Hiển thị thông báo ngắn rồi tự ẩn.
function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
}

// ============================================================================
// TreeView: vẽ rừng cây bằng D3. Toạ độ x = thứ hạng trung thứ tự (server tính), nên khi
// quay, mỗi nút giữ nguyên cột và chỉ đổi độ sâu → thấy rõ nút "leo" lên gốc.
// ============================================================================
const ROTATIONS = new Set(["zig", "zag", "zig-zig", "zag-zag", "zig-zag", "zag-zig"]);
const TREE_TAGS = ["L", "delete_node", "R"];

class TreeView {
  // Tạo các lớp SVG để vẽ cây và bật phóng to, thu nhỏ.
  constructor(svgSel, { code = false } = {}) {
    this.svg = d3.select(svgSel);
    this.code = code;
    // Lăn chuột để phóng to, kéo để di chuyển; nhấp đúp để về khung nhìn ban đầu.
    this.root = this.svg.append("g");
    this.gDepth = this.root.append("g");
    this.gEdges = this.root.append("g");
    this.gLabels = this.root.append("g");
    this.gTags = this.root.append("g");
    this.gNodes = this.root.append("g");
    this.zoom = d3.zoom().scaleExtent([0.3, 6])
      .on("zoom", (e) => this.root.attr("transform", e.transform));
    this.svg.call(this.zoom).on("dblclick.zoom", null)
      .on("dblclick", () => this.svg.transition().call(this.zoom.transform, d3.zoomIdentity));
    this.svg.attr("preserveAspectRatio", "xMidYMin meet").attr("viewBox", "0 0 600 300");
  }

  // Tính chiều rộng của nút theo nhãn và loại cây.
  width(n) {
    if (this.code) return n.leaf ? 30 : 16;
    return Math.max(34, n.label.length * 8 + 16);
  }

  // Tính tọa độ nút theo thứ tự duyệt và độ sâu.
  layout(nodes) {
    // Xếp theo thứ tự trung thứ tự, mỗi nút chiếm đúng bề rộng nhãn của nó. Độ rộng chỉ phụ
    // thuộc nhãn nên cột của một nút không đổi khi quay.
    const dy = 66;
    const gap = 50;
    const pad = this.code ? 10 : 6;
    const pos = new Map();
    let cursor = 0, prevW = 0, prevTree = null;
    for (const n of [...nodes].sort((a, b) => a.x - b.x)) {
      const w = this.code ? 26 : this.width(n);
      if (prevTree !== null) cursor += prevW / 2 + w / 2 + pad + (n.tree !== prevTree ? gap : 0);
      pos.set(n.id, { x: cursor, y: n.depth * dy });
      prevW = w;
      prevTree = n.tree;
    }
    return pos;
  }

  // Vẽ trạng thái cây mới và tô sáng các nút liên quan.
  render(nodes, hl = {}, duration = 500) {
    const pos = this.layout(nodes);
    const path = new Set(hl.path || []);
    const match = new Set(hl.match || []);
    const focus = new Set(hl.focus || []);
    const main = hl.main;
    const t = this.svg.transition().duration(duration);

    // Khung nhìn tự co giãn theo cây.
    const xs = nodes.map((n) => pos.get(n.id).x);
    const ys = nodes.map((n) => pos.get(n.id).y);
    let minX = d3.min(xs) ?? 0, maxX = d3.max(xs) ?? 0, maxY = d3.max(ys) ?? 0;
    let w = maxX - minX + 120, h = maxY + 110;
    if (w < 600) { minX -= (600 - w) / 2; w = 600; }
    if (h < 300) h = 300;
    t.attr("viewBox", `${minX - 60} -45 ${w} ${h}`);

    // Vạch độ sâu: cây xếp theo thứ tự khoá nên gốc có thể nằm lệch sang mép, vạch giúp thấy
    // nút nào ở độ sâu 0.
    const depthData = this.code || !nodes.length ? [] : d3.range(maxY / 66 + 1);
    const guide = this.gDepth.selectAll("g.depth").data(depthData, (d) => d).join(
      (enter) => {
        const g = enter.append("g").attr("class", "depth").style("opacity", 0);
        g.append("line");
        g.append("text").text((d) => d);
        return g;
      },
      (update) => update,
      (exit) => exit.remove(),
    );
    guide.transition(t).style("opacity", 1);
    guide.select("line").transition(t)
      .attr("x1", minX - 40).attr("x2", minX - 60 + w).attr("y1", (d) => d * 66).attr("y2", (d) => d * 66);
    guide.select("text").transition(t).attr("x", minX - 48).attr("y", (d) => d * 66 + 4);

    // Cạnh.
    const edgeData = nodes.filter((n) => n.parent !== null);
    this.gEdges.selectAll("line").data(edgeData, (d) => d.id).join(
      (enter) => enter.append("line").attr("class", "edge")
        .attr("x1", (d) => pos.get(d.parent).x).attr("y1", (d) => pos.get(d.parent).y)
        .attr("x2", (d) => pos.get(d.id).x).attr("y2", (d) => pos.get(d.id).y)
        .style("opacity", 0),
      (update) => update,
      (exit) => exit.transition(t).style("opacity", 0).remove(),
    ).classed("hl", (d) => path.has(d.id) && path.has(d.parent))
      .transition(t).style("opacity", 1)
      .attr("x1", (d) => pos.get(d.parent).x).attr("y1", (d) => pos.get(d.parent).y)
      .attr("x2", (d) => pos.get(d.id).x).attr("y2", (d) => pos.get(d.id).y);

    // Nhãn 0/1 trên cạnh (chỉ ở cây mã nén).
    const labelData = this.code ? edgeData : [];
    // Tính vị trí giữa cạnh để đặt nhãn bit.
    const mid = (d) => {
      const a = pos.get(d.parent), b = pos.get(d.id);
      return `translate(${(a.x + b.x) / 2},${(a.y + b.y) / 2})`;
    };
    this.gLabels.selectAll("g.edge-label").data(labelData, (d) => d.id).join(
      (enter) => {
        const g = enter.append("g").attr("class", "edge-label").attr("transform", mid)
          .style("opacity", 0);
        g.append("rect").attr("x", -7).attr("y", -8).attr("width", 14).attr("height", 16)
          .attr("rx", 3);
        g.append("text");
        return g;
      },
      (update) => update,
      (exit) => exit.remove(),
    ).call((g) => g.select("text").text((d) => (d.side === "L" ? "0" : "1")))
      .transition(t).style("opacity", 1).attr("transform", mid);

    // Nhãn L / delete_node / R khi cây bị tách (slide 12, bước 1).
    const trees = new Set(nodes.map((n) => n.tree));
    // Cây đơn: gắn nhãn "gốc" lên gốc (trừ cây mã nén).
    const roots = trees.size > 1 || !this.code ? nodes.filter((n) => n.parent === null) : [];
    this.gTags.selectAll("text").data(roots, (d) => d.tree).join(
      (enter) => enter.append("text").attr("class", "tree-tag").style("opacity", 0),
      (update) => update,
      (exit) => exit.remove(),
    ).text((d) => (trees.size > 1 ? TREE_TAGS[d.tree] ?? "" : "gốc"))
      .transition(t).style("opacity", 1)
      .attr("x", (d) => pos.get(d.id).x).attr("y", (d) => pos.get(d.id).y - 28);

    // Nút.
    // Chọn các lớp CSS theo vai trò và trạng thái của nút.
    const cls = (d) => {
      const c = ["node"];
      if (this.code) c.push(d.leaf ? "leafcode" : "internal");
      if (d.parent === null && trees.size === 1) c.push("root");
      if (path.has(d.id)) c.push("path");
      if (match.has(d.id)) c.push("match");
      if (focus.has(d.id)) c.push("focus");
      if (d.id === main) c.push("focus0");
      if (d.role === "delete") c.push("delete");
      return c.join(" ");
    };
    // Tạo phép dịch SVG để đặt nút vào đúng tọa độ.
    const tr = (d) => `translate(${pos.get(d.id).x},${pos.get(d.id).y})`;
    this.gNodes.selectAll("g.node").data(nodes, (d) => d.id).join(
      (enter) => {
        const g = enter.append("g").attr("transform", tr).style("opacity", 0);
        g.append("rect");
        g.append("text");
        return g;
      },
      (update) => update,
      (exit) => exit.transition(t).style("opacity", 0).remove(),
    ).attr("class", cls)
      .call((g) => g.select("rect")
        .attr("x", (d) => -this.width(d) / 2).attr("y", (d) => (this.code && !d.leaf ? -8 : -15))
        .attr("width", (d) => this.width(d)).attr("height", (d) => (this.code && !d.leaf ? 16 : 30))
        .attr("rx", (d) => (this.code && d.leaf ? 5 : 15)))
      .call((g) => g.select("text").text((d) => d.label))
      .transition(t).style("opacity", 1).attr("transform", tr);
  }
}

// ============================================================================
// Player: phát lại từng bước do server ghi lại (tua tới/lui, tự chạy, chỉnh tốc độ).
// ============================================================================
const ACTION_NAME = {
  path: "Tìm đường", insert: "Chèn", found: "Tìm thấy", done: "Xong", splayed: "Đã về gốc",
  split: "Tách", join: "Nối", remove: "Xóa", empty: "Rỗng", start: "Bắt đầu", emit: "Mã hoá",
};

// Chọn lớp CSS cho nhãn của thao tác.
function badgeClass(action) {
  if (action === "zig" || action === "zag") return "zig";
  if (action === "zig-zig" || action === "zag-zag") return "zigzig";
  if (action === "zig-zag" || action === "zag-zig") return "zigzag";
  return "other";
}

// Lấy tên hiển thị của thao tác mô phỏng.
function actionLabel(action) {
  if (ROTATIONS.has(action)) return action.split("-").map((s) => s[0].toUpperCase() + s.slice(1)).join("-");
  return ACTION_NAME[action] || action;
}

// Xác định nút và đường đi cần tô sáng ở một bước.
function highlightOf(step) {
  if (ROTATIONS.has(step.action)) {
    return { main: step.focus[0], focus: step.focus.slice(1) };
  }
  if (step.action === "path" || step.action === "emit" || step.action === "insert") {
    return { path: step.focus, main: step.focus[step.focus.length - 1] };
  }
  return { main: step.focus[0], focus: step.focus.slice(1) };
}

class Player {
  // Tạo bộ điều khiển phát lại và gắn sự kiện cho các nút.
  constructor(elId, view, { onStep } = {}) {
    this.view = view;
    this.onStep = onStep;
    this.steps = [];
    this.i = 0;
    this.timer = null;
    const el = document.getElementById(elId);
    el.innerHTML = `
      <div class="msg"></div>
      <div class="ctrl">
        <button data-a="first" title="Bước đầu">⏮</button>
        <button data-a="prev" title="Lùi một bước">|◀</button>
        <button data-a="play" title="Chạy / dừng">▶</button>
        <button data-a="next" title="Tới một bước">▶|</button>
        <button data-a="last" title="Bước cuối">⏭</button>
        <span class="count"></span>
        <span class="stats"></span>
        <span class="speed">Chậm <input type="range" min="250" max="2500" step="50" value="1300"
          class="spd" style="direction: rtl"> Nhanh</span>
      </div>`;
    this.msg = el.querySelector(".msg");
    this.count = el.querySelector(".count");
    this.statsEl = el.querySelector(".stats");
    this.playBtn = el.querySelector('[data-a="play"]');
    this.speed = el.querySelector(".spd");
    el.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      const a = b.dataset.a;
      if (a === "play") return this.timer ? this.pause() : this.play();
      this.pause();
      if (a === "first") this.show(0);
      if (a === "prev") this.show(Math.max(0, this.i - 1));
      if (a === "next") this.show(Math.min(this.steps.length - 1, this.i + 1));
      if (a === "last") this.show(this.steps.length - 1);
    }));
    this.setMessage("Chọn một thao tác để bắt đầu.");
  }

  // Đọc thời gian chờ giữa hai bước theo thanh tốc độ.
  interval() { return Number(this.speed.value); }

  // Cập nhật nội dung mô tả bước hiện tại.
  setMessage(html) { this.msg.innerHTML = html; }

  // Hiển thị số liệu của thao tác đang phát lại.
  setStats(stats) {
    if (!stats) { this.statsEl.textContent = ""; return; }
    const parts = [];
    if (stats.depth !== null && stats.depth !== undefined) parts.push(`độ sâu trước splay: ${stats.depth}`);
    if (stats.comparisons) parts.push(`nút đã duyệt: ${stats.comparisons}`);
    parts.push(`phép quay: ${stats.rotations}`);
    this.statsEl.textContent = parts.join(" · ");
  }

  // Nạp các bước mới và bắt đầu phát nếu được bật.
  load(steps, stats, { autoplay = true } = {}) {
    this.pause();
    this.steps = steps;
    this.setStats(stats);
    this.show(0);
    if (autoplay && steps.length > 1) this.play();
  }

  // Xóa lượt phát hiện tại và hiển thị trạng thái mới.
  clear(message, tree) {
    this.pause();
    this.steps = [];
    this.count.textContent = "";
    this.setStats(null);
    this.setMessage(message);
    if (tree) this.view.render(tree, {});
  }

  // Hiển thị cây, mô tả và số thứ tự của bước được chọn.
  show(i) {
    if (!this.steps.length) return;
    this.i = i;
    const s = this.steps[i];
    const dur = Math.min(650, this.interval() * 0.6);
    this.view.render(s.tree, highlightOf(s), dur);
    const slide = s.slide ? `<span class="badge slide">Slide ${s.slide}</span>` : "";
    this.setMessage(`<span class="badge ${badgeClass(s.action)}">${actionLabel(s.action)}</span>${slide} ${escapeHtml(s.message)}`);
    this.count.textContent = `bước ${i + 1}/${this.steps.length}`;
    if (this.onStep) this.onStep(s, i, this.steps);
  }

  // Bắt đầu tự động phát các bước mô phỏng.
  play() {
    if (this.i >= this.steps.length - 1) this.show(0);
    this.playBtn.textContent = "⏸";
    // Chuyển sang bước kế hoặc dừng ở bước cuối.
    const tick = () => {
      if (this.i >= this.steps.length - 1) return this.pause();
      this.show(this.i + 1);
      this.timer = setTimeout(tick, this.interval());
    };
    this.timer = setTimeout(tick, this.interval());
  }

  // Tạm dừng phát và cập nhật nút điều khiển.
  pause() {
    clearTimeout(this.timer);
    this.timer = null;
    this.playBtn.textContent = "▶";
  }
}

// Thoát ký tự đặc biệt trước khi chèn văn bản vào HTML.
function escapeHtml(s) {
  return s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

// Thêm thao tác vào đầu lịch sử và giới hạn 30 mục.
function addHistory(listId, text) {
  const ol = document.getElementById(listId);
  const li = document.createElement("li");
  li.textContent = text;
  ol.prepend(li);
  while (ol.children.length > 30) ol.lastChild.remove();
}

// ============================================================================
// Tab: Sân chơi Splay
// ============================================================================
const play = (() => {
  const view = new TreeView("#play-svg");
  const player = new Player("play-player", view);
  let keys = [];
  // Tìm phần tử giao diện theo ID.
  const $ = (id) => document.getElementById(id);

  // Lưu các khóa hiện có để chọn thao tác ngẫu nhiên.
  function remember(tree) { keys = tree.map((n) => Number(n.label)); }

  // Tạo mô tả số nút và chiều cao của cây.
  function summary(st) {
    return `Cây có ${st.size} nút, chiều cao ${st.height}.`;
  }

  // Dựng lại cây theo mẫu đang chọn và xóa lịch sử.
  async function reset() {
    const st = await api("/api/tree/reset", { preset: $("play-preset").value, n: Number($("play-n").value) });
    remember(st.tree);
    $("play-history").innerHTML = "";
    player.clear(summary(st), st.tree);
  }

  // Gửi thao tác cây tới API và phát các bước trả về.
  async function op(kind, key) {
    if (!Number.isInteger(key)) return toast("Nhập khoá là số nguyên.");
    const body = { op: kind, key, splay: $("play-splay-insert").checked };
    const res = await api("/api/tree/op", body);
    const last = res.steps[res.steps.length - 1];
    remember(last.tree);
    const rot = res.stats.rotations;
    const verb = { search: "Tìm", insert: "Chèn", delete: "Xóa" }[kind];
    let outcome;
    if (kind === "search") outcome = res.found ? "thấy" : "không có";
    if (kind === "insert") outcome = res.inserted ? "đã chèn" : "đã có";
    if (kind === "delete") outcome = res.deleted ? "đã xóa" : "không có";
    addHistory("play-history", `${verb} ${key}: ${outcome}, ${rot} phép quay, cao ${res.height}`);
    player.load(res.steps, res.stats);
  }

  // Chọn và thực hiện thao tác cây ngẫu nhiên.
  function randomOp() {
    const r = Math.random();
    const existing = keys.length ? keys[Math.floor(Math.random() * keys.length)] : 1;
    if (r < 0.5 && keys.length) return op("search", existing);
    if (r < 0.8 || !keys.length) return op("insert", Math.floor(Math.random() * 99) + 1);
    return op("delete", existing);
  }

  // Đọc khóa dạng số từ ô nhập.
  const key = () => Number($("play-key").value);
  $("play-search").onclick = () => op("search", key());
  $("play-insert").onclick = () => op("insert", key());
  $("play-delete").onclick = () => op("delete", key());
  $("play-key").addEventListener("keydown", (e) => { if (e.key === "Enter") op("search", key()); });
  $("play-random").onclick = randomOp;
  $("play-reset").onclick = reset;

  return { init: reset };
})();

// ============================================================================
// Tab: Autocomplete
// ============================================================================
const ac = (() => {
  const view = new TreeView("#ac-svg");
  const player = new Player("ac-player", view);
  // Tìm phần tử giao diện theo ID.
  const $ = (id) => document.getElementById(id);
  const input = $("ac-input");
  const list = $("ac-suggest");
  let current = [];
  let shownPrefix = "";
  let sel = -1;
  let debounce = null;

  // Vẽ danh sách gợi ý và đánh dấu từ đang được chọn.
  function drawList() {
    list.innerHTML = "";
    current.forEach((s, i) => {
      const li = document.createElement("li");
      if (i === sel) li.classList.add("sel");
      li.innerHTML = `<span>${escapeHtml(s.word)}</span><small>độ sâu ${s.depth}</small>`;
      li.onclick = () => choose(s.word);
      list.appendChild(li);
    });
  }

  // Lấy gợi ý theo tiền tố và tô sáng đường tìm trên cây.
  async function suggest() {
    const prefix = input.value.trim();
    player.pause();
    if (!prefix) {
      current = [];
      shownPrefix = "";
      sel = -1;
      drawList();
      const st = await api("/api/ac/state");
      view.render(st.tree, {});
      return;
    }
    const res = await api("/api/ac/suggest", { prefix });
    if (prefix !== input.value.trim()) return;
    current = res.suggestions;
    shownPrefix = prefix;
    sel = current.length ? 0 : -1;
    drawList();
    view.render(res.tree, { path: res.path, match: res.matches });
    player.setStats(null);
    player.setMessage(current.length
      ? `Tiền tố "<b>${escapeHtml(prefix)}</b>": ${res.matches.length} từ khớp. Gợi ý xếp theo độ sâu (nông ≈ dùng gần đây).`
      : `Không có từ nào bắt đầu bằng "<b>${escapeHtml(prefix)}</b>". Enter để thêm từ mới.`);
  }

  // Cập nhật số từ đang có trong từ điển.
  function setCount(size) { $("ac-count").textContent = `(${size} từ)`; }

  // Thêm các từ đã nhập và hiển thị các bước cập nhật cây.
  async function addWords() {
    const text = $("ac-word").value.trim();
    if (!text) return toast("Nhập từ cần thêm.");
    const res = await api("/api/ac/add", { text });
    setCount(res.size);
    const parts = [];
    if (res.added.length) parts.push(`thêm ${res.added.join(", ")}`);
    if (res.existed.length) parts.push(`đã có ${res.existed.join(", ")}`);
    addHistory("ac-history", `${parts.join("; ")} · ${res.stats.rotations} phép quay`);
    toast(res.added.length ? `Đã thêm ${res.added.length} từ.` : "Các từ này đã có trong từ điển.");
    $("ac-word").value = "";
    player.load(res.steps, res.stats);
  }

  // Xóa từ đã nhập và hiển thị kết quả.
  async function deleteWord() {
    const word = $("ac-word").value.trim();
    if (!word) return toast("Nhập từ cần xóa.");
    const res = await api("/api/ac/delete", { word });
    setCount(res.size);
    addHistory("ac-history", res.deleted ? `xóa ${res.word} · ${res.stats.rotations} phép quay`
      : `xóa ${res.word}: không có trong từ điển`);
    toast(res.deleted ? `Đã xóa "${res.word}".` : `"${res.word}" không có trong từ điển.`);
    if (res.deleted) $("ac-word").value = "";
    player.load(res.steps, res.stats);
  }

  // Chọn từ rồi phát các bước đưa từ về gốc.
  async function choose(word) {
    const res = await api("/api/ac/select", { word });
    setCount(res.size);
    addHistory("ac-history", `${res.word}${res.inserted ? " (mới)" : ""}: độ sâu ${res.stats.depth ?? 0} → 0, ${res.stats.rotations} phép quay`);
    input.value = "";
    current = [];
    shownPrefix = "";
    sel = -1;
    drawList();
    player.load(res.steps, res.stats);
  }

  input.addEventListener("input", () => { clearTimeout(debounce); debounce = setTimeout(suggest, 120); });
  // Bỏ dấu để nhận ra từ đã gõ đủ khi nhấn Enter.
  const foldWord = (word) => word.normalize("NFD").replace(/\p{Mn}/gu, "").replaceAll("đ", "d");
  // Di chuyển trong danh sách gợi ý và xác nhận từ bằng bàn phím.
  input.addEventListener("keydown", (e) => {
    if (e.isComposing) return;
    if (e.key === "ArrowDown" && current.length) { sel = (sel + 1) % current.length; drawList(); e.preventDefault(); }
    if (e.key === "ArrowUp" && current.length) { sel = (sel - 1 + current.length) % current.length; drawList(); e.preventDefault(); }
    if (e.key === "Enter") {
      const typed = input.value.trim();
      if (!typed) return;
      const word = typed.toLowerCase().normalize("NFC");
      const folded = foldWord(word);
      const suggestions = shownPrefix === typed ? current : [];
      const match = suggestions.find((s) => s.word === word)
        ?? suggestions.find((s) => foldWord(s.word) === folded);
      choose(match?.word ?? suggestions[sel]?.word ?? typed);
    }
  });
  $("ac-add").onclick = addWords;
  $("ac-del").onclick = deleteWord;
  $("ac-word").addEventListener("keydown", (e) => { if (e.key === "Enter") addWords(); });
  // Khôi phục từ điển mặc định và xóa lịch sử.
  $("ac-reset").onclick = async () => {
    const st = await api("/api/ac/reset", {});
    setCount(st.size);
    $("ac-history").innerHTML = "";
    player.clear(`Từ điển có ${st.size} từ, chiều cao ${st.height}.`, st.tree);
  };

  // Tải trạng thái từ điển khi mở giao diện.
  async function init() {
    const st = await api("/api/ac/state");
    setCount(st.size);
    player.clear(`Từ điển có ${st.size} từ, chiều cao ${st.height}. Gõ một tiền tố ở bên trái.`, st.tree);
  }
  return { init };
})();

// ============================================================================
// Tab: Nén dữ liệu
// ============================================================================
const code = (() => {
  const view = new TreeView("#code-svg", { code: true });
  // Tìm phần tử giao diện theo ID.
  const $ = (id) => document.getElementById(id);
  const out = $("code-output");
  let mode = "encode";
  let source = "";

  // Cập nhật đoạn chuỗi và dãy bit đã xử lý ở bước hiện tại.
  function onStep(step, i, steps) {
    let last = null;
    for (let j = i; j >= 0; j--) if (steps[j].action === "emit") { last = steps[j]; break; }
    if (mode === "encode") {
      const pos = last ? last.extra.pos : -1;
      const bits = last ? last.extra.bits : "";
      const curLen = last ? last.extra.code.length : 0;
      const txt = [...source].map((c, k) => k < pos ? `<span class="done">${escapeHtml(c)}</span>`
        : k === pos ? `<span class="cur">${escapeHtml(c)}</span>` : escapeHtml(c)).join("");
      out.innerHTML = `xâu: ${txt}<br>bit: <span class="done">${bits.slice(0, bits.length - curLen)}</span><span class="cur">${bits.slice(bits.length - curLen)}</span>`;
    } else {
      const pos = last ? last.extra.pos : 0;
      const text = last ? last.extra.text : "";
      out.innerHTML = `bit: <span class="done">${source.slice(0, pos)}</span>${source.slice(pos)}<br>xâu: <span class="done">${escapeHtml(text)}</span>`;
    }
  }

  const player = new Player("code-player", view, { onStep });

  // Mã hóa chuỗi qua API và hiển thị từng bước.
  async function encode(text, autoplay = true) {
    mode = "encode";
    source = text;
    const res = await api("/api/code/encode", { alphabet: $("code-alpha").value, text });
    if (text) $("code-bits").value = res.bits;
    player.load(res.steps, res.stats, { autoplay });
  }

  // Giải mã dãy bit qua API và hiển thị từng bước.
  async function decode() {
    mode = "decode";
    source = $("code-bits").value.trim();
    const res = await api("/api/code/decode", { alphabet: $("code-alpha").value, bits: source });
    player.load(res.steps, res.stats);
  }

  $("code-encode").onclick = () => encode($("code-text").value);
  $("code-decode").onclick = decode;
  return { init: () => encode("", false) };
})();

// ============================================================================
// Tab: So sánh Splay với BST thường
// ============================================================================
const cmp = (() => {
  const vSplay = new TreeView("#cmp-svg-splay");
  const vBst = new TreeView("#cmp-svg-bst");
  // Tìm phần tử giao diện theo ID.
  const $ = (id) => document.getElementById(id);
  const slider = $("cmp-slider");
  let data = null;
  let timer = null;

  // Tìm mã định danh của nút ứng với khóa cần tô sáng.
  function nodeId(tree, key) {
    const n = tree.find((d) => d.label === String(key));
    return n ? n.id : undefined;
  }

  // Hiển thị hai cây và số liệu tại thao tác được chọn.
  function show(i, dur = 300) {
    if (!data) return;
    const f = data.frames[i];
    slider.value = i;
    vSplay.render(f.splay.tree, { main: nodeId(f.splay.tree, f.key) }, dur);
    vBst.render(f.bst.tree, { main: nodeId(f.bst.tree, f.key) }, dur);
    const verb = f.op === "insert" ? "Chèn" : "Tìm";
    $("cmp-label").textContent = `Thao tác ${i + 1}/${data.frames.length}: ${verb} ${f.key}`;
    // Cộng số nút đã duyệt của một cây đến thao tác hiện tại.
    const sum = (k) => d3.sum(data.frames.slice(0, i + 1), (x) => x[k].stats.comparisons);
    const rot = d3.sum(data.frames.slice(0, i + 1), (x) => x.splay.stats.rotations);
    $("cmp-stats").innerHTML =
      `<b>Thao tác này</b> (số nút duyệt)<br>splay ${f.splay.stats.comparisons} · BST ${f.bst.stats.comparisons}<br>` +
      `<b>Cộng dồn</b><br>splay ${sum("splay")} · BST ${sum("bst")}<br>` +
      `<b>Chiều cao</b><br>splay ${f.splay.height} · BST ${f.bst.height} · log₂n ≈ ${data.log2n.toFixed(1)}<br>` +
      `<b>Phép quay của splay</b> ${rot}`;
    drawChart(i);
  }

  // Vẽ biểu đồ chi phí từng thao tác và đánh dấu bước hiện tại.
  function drawChart(cursor) {
    const svg = d3.select("#cmp-chart");
    const W = svg.node().clientWidth || 800, H = svg.node().clientHeight || 190;
    const m = { l: 44, r: 200, t: 26, b: 28 };
    svg.attr("viewBox", `0 0 ${W} ${H}`);
    svg.selectAll("*").remove();
    if (!data) return;
    const n = data.frames.length;
    const x = d3.scaleLinear().domain([0, n - 1]).range([m.l, W - m.r]);
    const ymax = d3.max(data.frames, (f) => Math.max(f.splay.stats.comparisons, f.bst.stats.comparisons));
    const y = d3.scaleLinear().domain([0, ymax]).nice().range([H - m.b, m.t]);
    svg.append("g").attr("class", "chart-axis").attr("transform", `translate(0,${H - m.b})`)
      .call(d3.axisBottom(x).ticks(10).tickFormat((d) => d + 1));
    svg.append("g").attr("class", "chart-axis").attr("transform", `translate(${m.l},0)`)
      .call(d3.axisLeft(y).ticks(5));
    svg.append("line").attr("x1", m.l).attr("x2", W - m.r)
      .attr("y1", y(data.log2n + 1)).attr("y2", y(data.log2n + 1))
      .attr("stroke", "#16a34a").attr("stroke-dasharray", "5 4");
    const series = [["bst", "#64748b", "BST thường"], ["splay", "#f0883e", "Splay tree"]];
    for (const [k, color] of series) {
      svg.append("path").attr("class", "chart-line").attr("stroke", color)
        .attr("d", d3.line().x((_, i) => x(i)).y((f) => y(f[k].stats.comparisons))(data.frames));
    }
    svg.append("line").attr("x1", x(cursor)).attr("x2", x(cursor)).attr("y1", m.t)
      .attr("y2", H - m.b).attr("stroke", "#2563eb").attr("stroke-width", 1.5);
    const lg = svg.append("g").attr("class", "chart-legend").attr("transform", `translate(${W - m.r + 14},${m.t + 6})`);
    [...series, [null, "#16a34a", "log₂n + 1 (cây cân bằng)"]].forEach(([, color, label], i) => {
      lg.append("rect").attr("y", i * 20).attr("width", 14).attr("height", 3).attr("fill", color);
      lg.append("text").attr("x", 20).attr("y", i * 20 + 4).text(label);
    });
    svg.append("text").attr("x", m.l).attr("y", 10).attr("class", "chart-legend")
      .attr("fill", "#616e7c").text("Số nút duyệt mỗi thao tác");
  }

  // Chạy kịch bản so sánh đã chọn và hiển thị thao tác đầu tiên.
  async function run() {
    stop();
    data = await api("/api/compare/run", { scenario: $("cmp-scenario").value, n: Number($("cmp-n").value) });
    $("cmp-desc").textContent = data.description;
    slider.max = data.frames.length - 1;
    show(0, 0);
  }

  // Dừng phát tự động kịch bản so sánh.
  function stop() { clearInterval(timer); timer = null; $("cmp-play").textContent = "▶"; }
  // Bật hoặc tắt phát tự động các bước so sánh.
  function playToggle() {
    if (!data) return;
    if (timer) return stop();
    if (Number(slider.value) >= data.frames.length - 1) show(0);
    $("cmp-play").textContent = "⏸";
    timer = setInterval(() => {
      const i = Number(slider.value) + 1;
      if (i >= data.frames.length) return stop();
      show(i);
    }, 420);
  }

  $("cmp-run").onclick = run;
  $("cmp-play").onclick = playToggle;
  $("cmp-prev").onclick = () => { stop(); show(Math.max(0, Number(slider.value) - 1)); };
  $("cmp-next").onclick = () => { stop(); if (data) show(Math.min(data.frames.length - 1, Number(slider.value) + 1)); };
  slider.oninput = () => { stop(); show(Number(slider.value), 150); };
  window.addEventListener("resize", () => data && drawChart(Number(slider.value)));
  return { init: run, redraw: () => data && drawChart(Number(slider.value)) };
})();

// ============================================================================
// Chuyển tab
// ============================================================================
document.querySelectorAll(".tab").forEach((btn) => btn.addEventListener("click", () => {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b === btn));
  document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${btn.dataset.tab}`));
  if (btn.dataset.tab === "cmp") cmp.redraw();
}));

// ============================================================================
// Hướng dẫn: tự mở ở lần đầu, mở lại bằng nút "? Hướng dẫn"
// ============================================================================
(() => {
  const modal = document.getElementById("help");
  // Mở hộp hướng dẫn.
  const open = () => { modal.hidden = false; };
  // Đóng hộp hướng dẫn và lưu trạng thái đã xem.
  const close = () => { modal.hidden = true; localStorage.setItem("splaylab-help-seen", "1"); };
  document.getElementById("help-open").onclick = open;
  document.getElementById("help-close").onclick = close;
  document.getElementById("help-ok").onclick = close;
  modal.addEventListener("click", (e) => { if (e.target === modal) close(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !modal.hidden) close(); });
  if (!localStorage.getItem("splaylab-help-seen")) open();
})();

play.init();
ac.init();
code.init();
cmp.init();
