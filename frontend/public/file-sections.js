// Tách các khối dữ liệu nhị phân ra khỏi phần cấu trúc có nhiều chuỗi lặp.
// Không giải nén ZIP, diễn giải nội dung PDF hoặc sửa byte tài liệu.
const MAX_PARTS = 65535;
// Tạo DataView đúng vùng byte của mảng.
const viewOf = bytes => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);

// DOCX chứa các mục ZIP. Kích thước trong mỗi local header đủ để ghép lại
// phần dữ liệu theo thứ tự. Nếu thiếu kích thước (data descriptor), dùng SPLY v1.
// Đọc tiêu đề ZIP để tìm điểm bắt đầu và kích thước khối dữ liệu.
function zipEntry(view, start) {
  if (start + 30 > view.byteLength || view.getUint32(start, true) !== 0x04034b50) return null;
  const size = view.getUint32(start + 18, true);
  const end = start + 30 + view.getUint16(start + 26, true) + view.getUint16(start + 28, true);
  if (end > view.byteLength || size === 0xffffffff || (view.getUint16(start + 6, true) & 8)) return null;
  return { end, size };
}

// Tìm vị trí dãy byte từ chỉ số cho trước.
function findToken(bytes, token, from) {
  let i = bytes.indexOf(token[0], from);
  while (i >= 0 && !token.every((byte, j) => bytes[i + j] === byte)) {
    i = bytes.indexOf(token[0], i + 1);
  }
  return i;
}

// Chỉ dùng các dấu phân cách để chọn vùng byte. Ghi lại vị trí và độ dài
// chính xác, nên kể cả dấu phân cách trùng trong dữ liệu vẫn ghép lại được.
// Xác định vị trí và độ dài các khối stream của PDF.
function pdfBlocks(bytes) {
  const blocks = [];
  const stream = new TextEncoder().encode("stream");
  const endstream = new TextEncoder().encode("endstream");
  let pos = 0;
  while (blocks.length < MAX_PARTS) {
    const i = findToken(bytes, stream, pos);
    if (i < 0) break;
    pos = i + stream.length;
    if (bytes[i - 1] === 0x64) continue; // Bỏ qua "stream" trong "endstream".
    if (bytes[pos] === 13) pos++;
    if (bytes[pos] !== 10) continue;
    const start = pos + 1;
    const end = findToken(bytes, endstream, start);
    if (end < 0) break;
    if (end - start >= 128) blocks.push({ start, size: end - start });
    pos = end + endstream.length;
  }
  return blocks;
}

// Tách phần cấu trúc cần nén và các khối giữ nguyên của DOCX hoặc PDF.
export function splitSections(source, docx) {
  const view = viewOf(source);
  let blocks = [];
  if (docx) {
    let pos = 0;
    while (pos + 4 <= source.length && view.getUint32(pos, true) === 0x04034b50) {
      const entry = zipEntry(view, pos);
      if (!entry || blocks.length >= MAX_PARTS) return null;
      pos = entry.end + entry.size;
      if (pos > source.length) return null;
      blocks.push({ start: entry.end, size: entry.size });
    }
    if (pos + 4 > source.length || view.getUint32(pos, true) !== 0x02014b50) return null;
  } else {
    blocks = pdfBlocks(source);
  }

  const rawSize = blocks.reduce((n, block) => n + block.size, 0);
  if (!rawSize) return null;
  const structure = new Uint8Array(source.length - rawSize);
  const stored = new Uint8Array(rawSize + (docx ? 0 : blocks.length * 8));
  const info = viewOf(stored);
  let pos = 0, head = 0, tail = 0;
  for (const { start, size } of blocks) {
    structure.set(source.subarray(pos, start), head);
    head += start - pos;
    if (!docx) {
      info.setUint32(tail, start);
      info.setUint32(tail + 4, size);
      tail += 8;
    }
    stored.set(source.subarray(start, start + size), tail);
    tail += size;
    pos = start + size;
  }
  structure.set(source.subarray(pos), head);
  return { structure, stored };
}

// SPLY v2 : DOCX lưu nối tiếp các khối ZIP, PDF lưu từng bộ (vị trí, độ dài, dữ liệu).
// Ghép phần cấu trúc và các khối giữ nguyên để khôi phục tệp.
export function joinSections(structure, stored, docx, total) {
  const headers = viewOf(structure), info = viewOf(stored);
  const result = new Uint8Array(total);
  let pos = 0, head = 0, tail = 0, count = 0;
  while (tail < stored.length) {
    if (++count > MAX_PARTS) return null;
    let end, size;
    if (docx) {
      const entry = zipEntry(headers, head);
      if (!entry) return null;
      ({ end, size } = entry);
    } else {
      if (tail + 8 > stored.length) return null;
      const start = info.getUint32(tail);
      size = info.getUint32(tail + 4);
      tail += 8;
      if (start < pos || !size) return null;
      end = head + start - pos;
    }
    if (end > structure.length || tail + size > stored.length || pos + end - head + size > total) {
      return null;
    }
    result.set(structure.subarray(head, end), pos);
    pos += end - head;
    head = end;
    result.set(stored.subarray(tail, tail + size), pos);
    pos += size;
    tail += size;
  }
  if (pos + structure.length - head !== total) return null;
  result.set(structure.subarray(head), pos);
  return result;
}
