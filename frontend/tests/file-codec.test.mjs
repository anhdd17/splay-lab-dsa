import assert from "node:assert/strict";
import { test } from "node:test";
import { crc32 } from "node:zlib";
import { compress, compressForDownload, decompress, MAX_FILE } from "../public/file-codec.js";

// Chuyển chuỗi mẫu thành mảng byte UTF-8.
const text = value => new TextEncoder().encode(value);

test("Khôi phục đúng tên và toàn bộ byte của từng định dạng", () => {
  for (const [ext, source] of [
    ["TXT", text("\uFEFFHọc Splay 🌲\r\nDòng 2\n")],
    ["pdf", Uint8Array.from({length: 256}, (_, i) => i)],
    ["docx", Uint8Array.from({length: 65536}, (_, i) => (i % 2 ? i >> 9 : i >> 1))],
    ["txt", new Uint8Array()],
    ["txt", Uint8Array.of(255)],
  ]) {
    const name = "Bài tập.v1." + ext;
    const archive = compress(name, source);
    const suffix = ext.toLowerCase() === "txt" ? ext : "splay";
    assert.equal(archive.name, "Bài tập.v1_mahoa." + suffix);
    const restored = decompress(archive.data);
    assert.equal(restored.name, name);
    assert.deepEqual(restored.data, source);
    assert.deepEqual(restored.sample, archive.sample);
    assert.equal(restored.bits, archive.bits);
  }
});

test("Dãy bit khớp CodeTree của Python với 256 lá trên mỗi cây", () => {
  // Gọi _code_of và _splay_parent trên cây ứng với byte trước đó.
  const expected = [
    "01100001", "01100001", "100100", "01100011", "01100001", "10100",
    "01100001", "0011", "10110010", "01100001", "01", "10",
  ].join("");
  const { data, bits } = compress("x.pdf", text("aabcadabraaa"));
  const payload = data.subarray(15 + 5, -4);
  const binary = Array.from(payload, byte => byte.toString(2).padStart(8, "0")).join("");
  assert.equal(bits, expected.length);
  assert.equal(binary, expected.padEnd(binary.length, "0"));
  assert.equal(new DataView(data.buffer).getUint32(data.length - 4), crc32(data.subarray(0, -4)));
});

test("Nén thực sự khi dữ liệu lặp lại, kể cả khi bit cuối chưa đủ một byte", () => {
  const source = new Uint8Array(10000);
  const { data, bits } = compress("zeros.txt", source);
  assert.equal(bits, 8 + source.length - 1);
  assert.ok(data.length < source.length);
  assert.deepEqual(decompress(data).data, source);
});

test("Từ chối tệp sai định dạng, cắt ngắn, sửa bit hoặc có dữ liệu thừa", () => {
  const { data } = compress("test.pdf", text("%PDF-1.7"));
  for (const offset of [0, 4, 5, 9, 13, 15, data.length - 5, data.length - 1]) {
    const copy = data.slice();
    copy[offset] ^= 1;
    assert.throws(() => decompress(copy));
  }
  assert.throws(() => decompress(data.slice(0, -1)));
  assert.throws(() => decompress(Uint8Array.of(...data, 0)));
  assert.throws(() => decompress(new Uint8Array()));
});

test("Kiểm tra cả tên, kích thước và số bit khi CRC đúng", () => {
  const { data } = compress("test.pdf", text("a"));
  for (const [offset, value] of [[15, 47], [5, 2], [12, 7]]) {
    const copy = data.slice();
    copy[offset] = value;
    new DataView(copy.buffer).setUint32(copy.length - 4, crc32(copy.subarray(0, -4)));
    assert.throws(() => decompress(copy));
  }
  assert.throws(() => compress("../a.txt", text("a")));
  assert.throws(() => compress("test.png", text("a")));
  assert.throws(() => compress("test.pdf", new Uint8Array(MAX_FILE + 1)));
});

test("TXT đã nén là văn bản, giảm dung lượng và giải nén được qua nhiều khối Base64", () => {
  const source = text("Splay Tree – cấu trúc dữ liệu tự điều chỉnh.\r\n".repeat(5000));
  const { data, name, mime } = compress("Bài giảng.txt", source);
  assert.equal(name, "Bài giảng_mahoa.txt");
  assert.equal(mime, "text/plain");
  assert.ok(data.length < source.length && data.length > 65536);
  const contents = new TextDecoder("utf-8", {fatal: true}).decode(data);
  assert.match(contents, /^SPLY:[A-Za-z0-9+/]+=*$/);
  assert.deepEqual(decompress(data).data, source);
  // Phiên bản cũ lưu nguyên phần nhị phân này trong .splay.
  const legacy = Buffer.from(contents.slice(5), "base64");
  assert.deepEqual(decompress(legacy).data, source);
  assert.throws(() => compress(name, data), /đã được nén/);
  assert.throws(() => decompress(source));
  assert.throws(() => decompress(data.subarray(0, -1)));
  data[45000] ^= 1;
  assert.throws(() => decompress(data));
});

// Mẫu nhị phân xác định để kiểm tra trường hợp dữ liệu khó nén.
function binaryData(n) {
  let state = 42;
  return Uint8Array.from({ length: n }, () => {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    return state >>> 24;
  });
}

// Tạo mẫu DOCX có các khối ZIP để kiểm tra nén chọn lọc.
function docxFixture() {
  const chunks = [];
  for (const size of [0, 5000, 0, 4000, 0]) {
    const header = Buffer.alloc(30);
    const name = text("word/media/image.png");
    header.writeUInt32LE(0x04034b50);
    header.writeUInt32LE(size, 18);
    header.writeUInt16LE(name.length, 26);
    header.writeUInt16LE(4, 28);
    chunks.push(header, name, Buffer.alloc(4), binaryData(size));
  }
  chunks.push(text("PK\x01\x02"), text("word/media/image.png".repeat(80)));
  return new Uint8Array(Buffer.concat(chunks));
}

// Tạo mẫu PDF có các khối stream để kiểm tra nén chọn lọc.
function pdfFixture(block = binaryData(8000)) {
  return new Uint8Array(Buffer.concat([
    text("%PDF-1.7\n"), text("<< /Type /Page >>\n".repeat(100)),
    text("stream\r\n"), block, text("\nendstream\nstream\n"), block, text("\nendstream\n%%EOF"),
  ]));
}

test("SPLY v2 nén chọn lọc DOCX và PDF, bảo toàn byte và phát hiện hỏng khối lưu nguyên", () => {
  for (const [name, source] of [["bài.docx", docxFixture()], ["mẫu.pdf", pdfFixture()]]) {
    const archive = compressForDownload(name, source);
    assert.ok(archive.archiveSize < source.length);
    assert.ok(archive.codedSize < source.length);
    assert.equal(archive.data[4], 2);
    const result = decompress(archive.data);
    assert.equal(result.name, name);
    assert.equal(result.codedSize, archive.codedSize);
    assert.deepEqual(result.data, source);
    assert.deepEqual(result.sample, archive.sample);
    const damaged = archive.data.slice();
    damaged[damaged.length - 6] ^= 1;
    assert.throws(() => decompress(damaged));
    assert.throws(() => decompress(archive.data.subarray(0, -1)));
  }
});

test("Không ghép khối PDF ngoài phạm vi dù CRC đúng", () => {
  const { data, bits } = compressForDownload("t.pdf", pdfFixture());
  const view = new DataView(data.buffer);
  const firstBlock = 15 + view.getUint16(13) + 4 + Math.ceil(bits / 8);
  view.setUint32(firstBlock, 0xffffffff);
  view.setUint32(data.length - 4, crc32(data.subarray(0, -4)));
  assert.throws(() => decompress(data), /bị hỏng/);
});

test("Chọn v1 khi nén toàn tệp tốt hơn hoặc DOCX thiếu kích thước khối", () => {
  const docx = docxFixture();
  docx[6] = 8;
  for (const [name, source] of [["t.pdf", pdfFixture(new Uint8Array(5000))], ["t.docx", docx]]) {
    const { data, codedSize } = compress(name, source);
    assert.equal(data[4], 1);
    assert.equal(codedSize, source.length);
    assert.deepEqual(decompress(data).data, source);
  }
});

test("Không trả dữ liệu tải xuống khi dung lượng bằng hoặc lớn hơn bản gốc", () => {
  for (const n of [0, 3, 29]) {
    const result = compressForDownload("t.pdf", new Uint8Array(n));
    assert.ok(result.archiveSize >= n);
    if (n === 29) assert.equal(result.archiveSize, n);
    assert.equal(result.data, null);
  }
  assert.equal(compressForDownload("hello.txt", text("Hello!")).data, null);
  const source = text("Học cấu trúc dữ liệu. ".repeat(100));
  const { data } = compressForDownload("bài.txt", source);
  assert.ok(data.length < source.length);
  assert.deepEqual(decompress(data).data, source);
});
