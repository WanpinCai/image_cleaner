import { parseApiError, type ApiErrorBody } from "./errors";

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

export class UploadApiError extends Error {
  code: string;

  constructor(code: string, message: string) {
    super(message);
    this.name = "UploadApiError";
    this.code = code;
  }
}

export interface AutoUploadResult {
  /** Object URL for processed image (caller should revoke when done). */
  resultUrl: string;
  /** Blob for download. */
  resultBlob: Blob;
}

export async function uploadAutoRemove(image: File): Promise<AutoUploadResult> {
  const form = new FormData();
  form.append("file", image, image.name);

  const res = await fetch(`${API_BASE}/api/v1/images/upload`, {
    method: "POST",
    body: form,
  });

  const contentType = res.headers.get("content-type") ?? "";

  if (!res.ok) {
    let payload: unknown = null;
    if (contentType.includes("application/json")) {
      payload = await res.json().catch(() => null);
    }
    const message = parseApiError(payload, res.statusText || "上传失败");
    const code =
      payload &&
      typeof payload === "object" &&
      (payload as ApiErrorBody).error?.code
        ? (payload as ApiErrorBody).error.code
        : "UPLOAD_FAILED";
    throw new UploadApiError(code, message);
  }

  if (!contentType.includes("image/")) {
    throw new UploadApiError(
      "INVALID_RESPONSE",
      "服务器未返回图片，请确认后端已启动且依赖已安装",
    );
  }

  const resultBlob = await res.blob();
  const resultUrl = URL.createObjectURL(resultBlob);
  return { resultUrl, resultBlob };
}

export async function downloadBlob(blob: Blob, filename: string): Promise<void> {
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}
