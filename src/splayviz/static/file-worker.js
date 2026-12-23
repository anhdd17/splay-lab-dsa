import { compressForDownload, decompress, MAX_ARCHIVE, MAX_FILE } from "./file-codec.js";

self.onmessage = async ({ data: { file, decode } }) => {
  try {
    if (file.size > (decode ? MAX_ARCHIVE : MAX_FILE)) {
      throw new Error(`Tệp quá lớn. Giới hạn là ${decode ? 96 : 32} MiB.`);
    }
    const bytes = new Uint8Array(await file.arrayBuffer());
    const progress = fraction => self.postMessage({ fraction });
    const result = decode ? decompress(bytes, progress) : compressForDownload(file.name, bytes, progress);
    self.postMessage({ result }, result.data ? [result.data.buffer] : []);
  } catch (e) {
    self.postMessage({ error: e.message || "Không thể đọc tệp. Vui lòng thử lại." });
  }
};
