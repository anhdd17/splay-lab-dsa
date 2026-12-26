import { splitSections, joinSections } from "./file-sections.js";

// Định dạng SPLY v1, số nguyên big-endian:
// magic (4), phiên bản (1), số byte gốc (4), số bit mã (4), độ dài tên (2),
// tên UTF-8, mã Splay (bit cao trước, đệm 0), CRC32 của tất cả phần trên (4).
// v2 thêm số byte cấu trúc (4) sau tên và các khối giữ nguyên giữa mã Splay và CRC.
const MAGIC = 0x53504c59;
const HEADER = 15;
const CRC_SIZE = 4;
export const MAX_FILE = 32 * 1024 * 1024;
export const MAX_ARCHIVE = 96 * 1024 * 1024;
const INVALID = "Tệp bị hỏng hoặc chưa được nén bằng SplayLab. Hãy chọn bản đã nén.";
const TEXT_PREFIX = "SPLY:";
const TYPES = {
  pdf: "application/pdf",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  txt: "text/plain",
};

// Kiểm tra tên tệp và xác định tên bản nén cùng kiểu MIME.
function checkName(name) {
  const match = /^(.+)\.(pdf|docx|txt)$/i.exec(name);
  if (!match || /[\/\\:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/.test(name)) {
    throw new Error("Tên tệp không hợp lệ. Hãy chọn tệp PDF, DOCX hoặc TXT.");
  }
  const extension = match[2];
  const mime = TYPES[extension.toLowerCase()];
  const archive = match[1] + "_mahoa." + (mime === TYPES.txt ? extension : "splay");
  return { archive, mime };
}

// Tạo tên tải xuống cho bản nén.
export function archiveName(name) {
  return checkName(name).archive;
}

// TXT phải mở được như văn bản. Mỗi khối 3 byte tạo 4 ký tự Base64.
// Chia khối để tránh tạo chuỗi nhị phân lớn hoặc vượt giới hạn đối số của JS.
// Đóng gói dữ liệu nén thành văn bản Base64 có tiền tố SPLY.
function toText(bytes) {
  const length = TEXT_PREFIX.length + 4 * Math.ceil(bytes.length / 3);
  if (length > MAX_ARCHIVE) throw new Error("Tệp nén vượt giới hạn 96 MiB.");
  const result = new Uint8Array(length);
  const encoder = new TextEncoder();
  encoder.encodeInto(TEXT_PREFIX, result);
  for (let i = 0; i < bytes.length; i += 24576) {
    const base64 = btoa(String.fromCharCode(...bytes.subarray(i, i + 24576)));
    encoder.encodeInto(base64, result.subarray(TEXT_PREFIX.length + i / 3 * 4));
  }
  return result;
}

// Giải mã phần Base64 thành dữ liệu nén nhị phân.
function fromText(bytes) {
  const length = bytes.length - TEXT_PREFIX.length;
  if (length <= 0 || length % 4) throw new Error(INVALID);
  const result = new Uint8Array(length / 4 * 3);
  let written = 0;
  try {
    for (let i = TEXT_PREFIX.length; i < bytes.length; i += 32768) {
      const chunk = bytes.subarray(i, i + 32768);
      const binary = atob(String.fromCharCode(...chunk));
      if (binary.length !== chunk.length / 4 * 3 && i + chunk.length < bytes.length) {
        throw new Error(INVALID);
      }
      for (let j = 0; j < binary.length; j++) result[written++] = binary.charCodeAt(j);
    }
  } catch {
    throw new Error(INVALID);
  }
  return result.subarray(0, written);
}

// Nhận diện dấu đầu tệp nén SplayLab.
export function isArchive(bytes) {
  return bytes.length >= 5 && new DataView(bytes.buffer, bytes.byteOffset).getUint32(0) === MAGIC
    && (bytes[4] === 1 || bytes[4] === 2 || bytes[4] === TEXT_PREFIX.charCodeAt(4));
}

// Tạo bảng tra để tính CRC32 theo từng byte.
const crcTable = Uint32Array.from({ length: 256 }, (_, i) => {
  for (let j = 0; j < 8; j++) i = (i >>> 1) ^ ((i & 1) ? 0xedb88320 : 0);
  return i;
});

// Tính CRC32 để phát hiện dữ liệu tệp bị lỗi.
function crc32(bytes) {
  let crc = -1;
  for (let i = 0; i < bytes.length; i++) crc = (crc >>> 8) ^ crcTable[(crc ^ bytes[i]) & 255];
  return (crc ^ -1) >>> 0;
}

// Cây đầy đủ 256 lá, chỉ số 0 là rỗng, 1..255 là nút trong, 256+b là lá của byte b.
// Dùng mảng để không tạo đối tượng mới cho từng byte hoặc lưu ảnh chụp từng bước.
class ByteTree {
  // Khởi tạo cây mã đầy đủ với 256 lá cho các giá trị byte.
  constructor() {
    this.root = 1;
    this.parent = new Uint16Array(512);
    this.left = new Uint16Array(256);
    this.right = new Uint16Array(256);
    for (let i = 1; i < 256; i++) {
      this.left[i] = i * 2;
      this.right[i] = i * 2 + 1;
      this.parent[i * 2] = this.parent[i * 2 + 1] = i;
    }
  }

  // Quay nút trong lên trên cha và cập nhật liên kết.
  rotate(x) {
    const { parent, left, right } = this;
    const p = parent[x], g = parent[p];
    if (left[p] === x) {
      left[p] = right[x];
      parent[left[p]] = p;
      right[x] = p;
    } else {
      right[p] = left[x];
      parent[right[p]] = p;
      left[x] = p;
    }
    parent[p] = x;
    parent[x] = g;
    if (!g) this.root = x;
    else if (left[g] === p) left[g] = x;
    else right[g] = x;
  }

  // Như CodeTree._splay_parent trong compression.py, chỉ quay các nút trong.
  splayParent(leaf) {
    const x = this.parent[leaf];
    while (this.parent[x]) {
      const p = this.parent[x], g = this.parent[p];
      if (g) {
        const sameSide = (this.left[p] === x) === (this.left[g] === p);
        this.rotate(sameSide ? p : x); // Zig-Zig hoặc Zig-Zag
      }
      this.rotate(x);
    }
  }
}

// Mỗi giá trị byte trước đó chọn một cây riêng. Hai chiều cùng bắt đầu với ngữ cảnh 0.
// Mã hóa byte thành bit hoặc giải mã bit về byte bằng cây Splay.
function transform(plain, packed, offset, bitLimit, progress) {
  const decoding = bitLimit !== null;
  const trees = [];
  const path = new Uint8Array(256);
  const sample = [];
  let previous = 0, bits = 0;
  for (let i = 0; i < plain.length; i++) {
    if ((i & 65535) === 0) progress(i / plain.length);
    const tree = trees[previous] ??= new ByteTree();
    const start = bits;
    let leaf;
    if (decoding) {
      leaf = tree.root;
      while (leaf < 256) {
        if (bits >= bitLimit) throw new Error(INVALID);
        const bit = (packed[offset + (bits >>> 3)] >>> (7 - (bits & 7))) & 1;
        leaf = bit ? tree.right[leaf] : tree.left[leaf];
        bits++;
      }
      plain[i] = leaf - 256;
    } else {
      leaf = 256 + plain[i];
      let depth = 0;
      for (let n = leaf; tree.parent[n]; n = tree.parent[n]) {
        path[depth++] = Number(tree.right[tree.parent[n]] === n);
      }
      if (offset + Math.ceil((bits + depth) / 8) + CRC_SIZE > packed.length) {
        if (packed.length === MAX_ARCHIVE) throw new Error("Tệp nén vượt giới hạn 96 MiB.");
        const larger = new Uint8Array(Math.min(MAX_ARCHIVE, packed.length * 2));
        larger.set(packed);
        packed = larger;
      }
      while (depth) {
        packed[offset + (bits >>> 3)] |= path[--depth] << (7 - (bits & 7));
        bits++;
      }
    }
    // Minh hoạ ba byte đầu và tối đa ba mã ngắn hơn 8 bit khi cây đã thích nghi.
    if (i < 3 || (sample.length < 6 && bits - start < 8)) {
      let code = "";
      for (let j = start; j < bits; j++) {
        code += (packed[offset + (j >>> 3)] >>> (7 - (j & 7))) & 1;
      }
      sample.push({ position: i + 1, previous, byte: plain[i], code });
    }
    tree.splayParent(leaf);
    previous = plain[i];
  }
  if (decoding && bits !== bitLimit) throw new Error(INVALID);
  return { packed, bits, sample };
}

// Nén tệp và chọn bản nhỏ hơn giữa nén toàn tệp và nén chọn lọc.
export function compress(name, plain, progress = () => {}) {
  const { archive, mime } = checkName(name);
  if (isArchive(plain)) throw new Error("Tệp này đã được nén. Hãy chuyển sang tab Giải nén.");
  if (plain.length > MAX_FILE) throw new Error("Tệp gốc vượt giới hạn 32 MiB.");
  const filename = new TextEncoder().encode(name);
  if (filename.length > 1024) throw new Error("Tên tệp quá dài.");
  const base = HEADER + filename.length;
  const sections = mime === TYPES.txt ? null : splitSections(plain, mime === TYPES.docx);
  const full = transform(plain, new Uint8Array(base + plain.length + 64), base, null,
    sections ? f => progress(f * 0.8) : progress);
  let chosen = full;
  if (sections) {
    const partial = transform(sections.structure, new Uint8Array(base + sections.structure.length + 64),
      base + 4, null, f => progress(0.8 + f * 0.2));
    const partialSize = 4 + Math.ceil(partial.bits / 8) + sections.stored.length;
    if (partialSize < Math.ceil(full.bits / 8)) chosen = partial;
  }
  const selective = chosen !== full;
  const codedSize = selective ? sections.structure.length : plain.length;
  const { bits, sample } = chosen;
  const offset = base + (selective ? 4 : 0);
  const codeEnd = offset + Math.ceil(bits / 8);
  const end = codeEnd + (selective ? sections.stored.length : 0);
  const packed = selective ? new Uint8Array(end + CRC_SIZE) : full.packed;
  if (selective) {
    packed.set(chosen.packed.subarray(offset, codeEnd), offset);
    packed.set(sections.stored, codeEnd);
  }
  const view = new DataView(packed.buffer);
  view.setUint32(0, MAGIC);
  view.setUint8(4, selective ? 2 : 1);
  if (selective) view.setUint32(base, codedSize);
  view.setUint32(5, plain.length);
  view.setUint32(9, bits);
  view.setUint16(13, filename.length);
  packed.set(filename, HEADER);
  view.setUint32(end, crc32(packed.subarray(0, end)));
  const bytes = packed.subarray(0, end + CRC_SIZE);
  const text = mime === TYPES.txt;
  return { name: archive, mime: text ? TYPES.txt : "application/octet-stream",
    data: text ? toText(bytes) : bytes, bits, sample, codedSize };
}

// So sánh sau khi đã tính cả tên, CRC, bảng vị trí và Base64. Worker chỉ gửi
// thống kê nếu không giảm dung lượng, tránh tạo liên kết tải cho tệp lớn hơn.
// Chỉ trả dữ liệu tải xuống khi bản nén nhỏ hơn tệp gốc.
export function compressForDownload(name, plain, progress) {
  const { data, ...stats } = compress(name, plain, progress);
  return { ...stats, archiveSize: data.length, data: data.length < plain.length ? data : null };
}

// Kiểm tra bản nén và khôi phục tên, định dạng, nội dung gốc.
export function decompress(packed, progress = () => {}) {
  if (packed.length > MAX_ARCHIVE || !isArchive(packed)) throw new Error(INVALID);
  if (packed[4] === TEXT_PREFIX.charCodeAt(4)) packed = fromText(packed);
  if (packed.length < HEADER + CRC_SIZE) throw new Error(INVALID);
  const view = new DataView(packed.buffer, packed.byteOffset, packed.byteLength);
  if (view.getUint32(0) !== MAGIC) throw new Error(INVALID);
  const version = view.getUint8(4);
  if (version !== 1 && version !== 2) throw new Error(INVALID);
  const size = view.getUint32(5), bits = view.getUint32(9), nameSize = view.getUint16(13);
  const base = HEADER + nameSize;
  const offset = base + (version === 2 ? 4 : 0);
  const end = packed.length - CRC_SIZE;
  if (size > MAX_FILE || nameSize > 1024 || offset > end) throw new Error(INVALID);
  const codedSize = version === 2 ? view.getUint32(base) : size;
  const codeEnd = offset + Math.ceil(bits / 8);
  if (codedSize > size || bits < codedSize || bits > codedSize * 255 ||
      (version === 1 ? codeEnd !== end : codeEnd >= end || !codedSize || codedSize === size) ||
      crc32(packed.subarray(0, end)) !== view.getUint32(end)) throw new Error(INVALID);
  let name;
  try {
    name = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(packed.subarray(HEADER, base));
  } catch {
    throw new Error(INVALID);
  }
  const { mime } = checkName(name);
  if (version === 2 && mime === TYPES.txt) throw new Error(INVALID);
  const decoded = new Uint8Array(codedSize);
  const { sample } = transform(decoded, packed, offset, bits, progress);
  const data = version === 1 ? decoded
    : joinSections(decoded, packed.subarray(codeEnd, end), mime === TYPES.docx, size);
  if (!data) throw new Error(INVALID);
  return { name, mime, data, bits, sample, codedSize };
}
