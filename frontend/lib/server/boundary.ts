import "server-only";
import type { Failure } from "../connection";
import { ReadError } from "./backend";

const statusCodes: Record<Failure, number> = {
  denied: 403, configuration: 503, unauthorized: 401, invalid_response: 502,
  unavailable: 503, not_ready: 503, timeout: 504, invalid: 400, conflict: 409,
  missing: 404, busy: 503, evidence: 503,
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

export function guard(request: Request, kind: "read" | "page" | "submit" = "read") {
  const h = request.headers;
  const host = h.get("host") ?? "";
  const origin = h.get("origin");
  const site = h.get("sec-fetch-site");
  const write = kind === "submit";
  if (!/^(?:127\.0\.0\.1|localhost)(?::[1-9]\d{0,4})?$/.test(host)
    || Number(host.split(":")[1]) > 65535
    || ((origin !== null || write) && origin !== "http://" + host)
    || (write ? site !== "same-origin" || h.get("x-agentproof-action") !== "submit"
      : site !== null && site !== "same-origin" && site !== "none")) return failure("denied");
  if (request.method !== (write ? "POST" : "GET")) return failure("denied", 405);
  if (kind !== "page" && request.url.includes("?")) return failure("invalid");
  if (!write && (request.body || h.has("transfer-encoding")
    || (h.has("content-length") && h.get("content-length") !== "0"))) return failure("invalid");
}
