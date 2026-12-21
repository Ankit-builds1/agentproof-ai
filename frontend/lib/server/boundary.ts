import "server-only";
import type { Failure } from "../connection";
import { isDemo } from "../mode";
import { ReadError } from "./backend";

const statusCodes: Record<Failure, number> = {
  denied: 403, configuration: 503, unauthorized: 401, invalid_response: 502,
  unavailable: 503, not_ready: 503, timeout: 504, invalid: 400, conflict: 409,
  missing: 404, busy: 503, evidence: 503,
  missing_reference: 503, report_unavailable: 409, report_invalid: 422, report_mismatch: 422,
  report_unsupported: 422, verification_unavailable: 503, too_large: 413,
};

export function reply(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

export function failure(code: Failure, status = statusCodes[code]) {
  return reply({ status: "error", code }, status);
}

export function handled(error: unknown) {
  return failure(error instanceof ReadError ? error.code : "unavailable");
}

// Preserve the input bytes. The Python verifier must see duplicate members and original numeric tokens.
export async function readJsonBytes(request: Request, limit:number, timeout:number, report=false) {
  const h = request.headers;
  const bad = report ? "report_invalid" : "invalid";
  const large = report ? "too_large" : "invalid";
  if (h.get("content-type") !== "application/json" || h.has("content-encoding")) return failure(bad,415);
  if (Number(h.get("content-length")) > limit) return failure(large,413);
  const reader = request.body?.getReader();
  if (!reader) return failure(bad);
  let expired = false;
  const cancel = () => { void reader.cancel().catch(()=>undefined); };
  const timer = setTimeout(()=>{ expired=true; cancel(); },timeout);
  let buffer = Buffer.alloc(Math.min(limit,65536));
  let used = 0;
  try {
    while (true) {
      const {value,done} = await reader.read();
      if (expired) return failure("timeout",408);
      if (done) return buffer.subarray(0,used);
      const size = used + value.length;
      if (size > limit) { cancel(); return failure(large,413); }
      if (size > buffer.length) {
        const next = Buffer.alloc(Math.min(limit,Math.max(size,buffer.length*2)));
        buffer.copy(next);
        buffer = next;
      }
      buffer.set(value,used);
      used = size;
    }
  } catch {
    return failure(bad);
  } finally {
    clearTimeout(timer);
  }
}

export function guard(request: Request, kind: "read" | "page" | "submit" | "inspect" | "replay" = "read") {
  const h = request.headers;
  const host = h.get("host") ?? "";
  const origin = h.get("origin");
  const site = h.get("sec-fetch-site");
  const write = kind !== "read" && kind !== "page";
  if (isDemo && write) return failure("denied", 405);
  const hosted = isDemo && host === process.env.RENDER_EXTERNAL_HOSTNAME
    && /^[a-z0-9-]{1,63}\.onrender\.com$/.test(host);
  if ((!hosted && !/^(?:127\.0\.0\.1|localhost)(?::[1-9]\d{0,4})?$/.test(host))
    || Number(host.split(":")[1]) > 65535
    || ((origin !== null || write) && origin !== (hosted ? "https://" : "http://") + host)
    || (write ? site !== "same-origin" || h.get("x-agentproof-action") !== kind
      : site !== null && site !== "same-origin" && site !== "none")) return failure("denied");
  if (request.method !== (write ? "POST" : "GET")) return failure("denied", 405);
  if (kind !== "page" && request.url.includes("?")) return failure("invalid");
  if (!write && (request.body || h.has("transfer-encoding")
    || (h.has("content-length") && h.get("content-length") !== "0"))) return failure("invalid");
}
