export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
  };
}

export function parseApiError(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;

  const body = payload as Record<string, unknown>;

  if (body.error && typeof body.error === "object") {
    const err = body.error as Record<string, unknown>;
    if (typeof err.message === "string") return err.message;
  }

  if (typeof body.detail === "string") return body.detail;

  if (Array.isArray(body.detail)) {
    return body.detail
      .map((item) =>
        typeof item === "object" && item && "msg" in item
          ? String((item as { msg: string }).msg)
          : String(item),
      )
      .join("；");
  }

  return fallback;
}
