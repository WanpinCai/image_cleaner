import { parseApiError, type ApiErrorBody } from "./errors";

export interface ImageUploadResult {
  filename: string;
  stored_name: string;
  content_type: string | null;
  size_bytes: number;
  path: string;
  uploaded_at: string;
}

export interface AssetLinks {
  view: string;
  stream: string;
  expires_at: string | null;
}

export interface UploadResponse {
  message: string;
  file: ImageUploadResult;
  mask?: ImageUploadResult | null;
  result?: ImageUploadResult | null;
  original?: AssetLinks | null;
  processed?: AssetLinks | null;
  /** @deprecated use original.view */
  original_url?: string | null;
  /** @deprecated use processed.view */
  result_url?: string | null;
}

const API_BASE = import.meta.env.VITE_API_BASE ?? "";

export class UploadApiError extends Error {
  code: string;

  constructor(code: string, message: string) {
    super(message);
    this.name = "UploadApiError";
    this.code = code;
  }
}

export async function uploadForProcessing(
  image: File,
  mask: File,
): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", image, image.name);
  form.append("mask", mask, mask.name);

  // Backend aliases: /upload, /api/v1/upload, /api/v1/images/upload
  const res = await fetch(`${API_BASE}/api/v1/images/upload`, {
    method: "POST",
    body: form,
  });

  const payload: unknown = await res.json().catch(() => null);

  if (!res.ok) {
    const message = parseApiError(payload, res.statusText || "上传失败");
    const code =
      payload &&
      typeof payload === "object" &&
      (payload as ApiErrorBody).error?.code
        ? (payload as ApiErrorBody).error.code
        : "UPLOAD_FAILED";
    throw new UploadApiError(code, message);
  }

  return payload as UploadResponse;
}

export function resolveAssetUrl(path: string | null | undefined): string {
  if (!path) return "";
  if (path.startsWith("http")) return path;
  return `${API_BASE}${path}`;
}

/** Prefer API view URL; fall back to legacy result_url fields. */
export function pickViewUrl(
  links: AssetLinks | null | undefined,
  legacy?: string | null,
): string {
  const path = links?.view ?? legacy ?? "";
  return resolveAssetUrl(path);
}

/** Stream URL for downloading processed image bytes. */
export function pickStreamUrl(
  links: AssetLinks | null | undefined,
  legacy?: string | null,
): string {
  const path = links?.stream ?? links?.view ?? legacy ?? "";
  return resolveAssetUrl(path);
}

export async function downloadImage(
  url: string,
  filename: string,
): Promise<void> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error("下载失败，请稍后重试");
  }
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}
