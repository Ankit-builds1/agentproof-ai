import type { Connection, Failure } from "../../../lib/connection";
import { probe } from "../../../lib/server/backend";

export const dynamic = "force-dynamic";
const statusCodes: Record<Failure, number> = {
  denied: 403, configuration: 503, unauthorized: 401, invalid_response: 502,
  unavailable: 503, not_ready: 503, timeout: 504,
};

function reply(body: Connection, status: number) {
  return Response.json(body, { status, headers: { "Cache-Control": "no-store" } });
}

export async function GET(request: Request) {
  const { headers } = request;
  const host = headers.get("host") ?? "";
  const origin = headers.get("origin");
  const site = headers.get("sec-fetch-site");
  if (!/^(?:127\.0\.0\.1|localhost)(?::[1-9]\d{0,4})?$/.test(host)
    || Number(host.split(":")[1]) > 65535
    || (origin !== null && origin !== "http://" + host)
    || (site !== null && site !== "same-origin" && site !== "none")) {
    return reply({ status: "error", code: "denied" }, 403);
  }
  if (request.method !== "GET") return reply({ status: "error", code: "denied" }, 405);
  if (request.url.includes("?") || request.body || headers.has("transfer-encoding")
    || (headers.has("content-length") && headers.get("content-length") !== "0")) {
    return reply({ status: "error", code: "denied" }, 400);
  }
  const result = await probe();
  return reply(result, result.status === "connected" ? 200 : statusCodes[result.code]);
}
