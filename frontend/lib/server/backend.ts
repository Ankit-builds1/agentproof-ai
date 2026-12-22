import "server-only";
import { request } from "node:http";
import type { Connection, Failure } from "../connection";
import { isDemo } from "../mode";

const sample = "/v1/demo/sample";
const paths = ["/healthz", "/readyz", "/v1/runs?limit=1"] as const;
type ReadPath = typeof paths[number] | typeof sample | "/v1/dashboard/fixtures"
  | `/v1/dashboard/runs?${string}` | `/v1/dashboard/runs/${string}` | `/v1/runs/${string}/report`;
const MAX_BYTES = 16 * 1024;
const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;

type RunSummary = {
  id: string;
  state: "running" | "finalized" | "execution_error" | "abandoned";
  agent_version_id: string;
  suite_revision_id: string;
  policy_revision_id: string;
  created_at: string;
  decision_status: "pass" | "block" | "incomplete" | null;
};
type RunPage = { items: RunSummary[]; next_cursor: string | null };

function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

function isPage(value: unknown): value is RunPage {
  if (!record(value) || !Array.isArray(value.items) || value.items.length > 1) return false;
  const cursor = value.next_cursor;
  if (cursor !== null && (typeof cursor !== "string" || !cursor || cursor.length > 512 || !value.items.length)) return false;
  return value.items.every((item: unknown) => record(item)
    && [item.id, item.agent_version_id, item.suite_revision_id, item.policy_revision_id]
      .every(id => typeof id === "string" && uuid.test(id))
    && typeof item.created_at === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(item.created_at)
    && Number.isFinite(Date.parse(item.created_at))
    && new Date(item.created_at.slice(0, 10)).toISOString().slice(0, 10) === item.created_at.slice(0, 10)
    && Number(item.created_at.slice(11, 13)) < 24
    && typeof item.state === "string"
    && ["running", "finalized", "execution_error", "abandoned"].includes(item.state)
    && (item.decision_status === null || (item.state === "finalized"
      && typeof item.decision_status === "string"
      && ["pass", "block", "incomplete"].includes(item.decision_status))));
}

export class ReadError extends Error {
  constructor(readonly code: Failure) { super(code); }
}

// For syntactically valid JSON each colon outside a string denotes a member.
// If parsing collapsed duplicate names (including escaped ones), fewer survive.
export function parseBody(bytes: Buffer): unknown {
  const raw = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  const parsed: unknown = JSON.parse(raw);
  const members = (json: string) => json.replace(/"(?:[^"\\]|\\.)*"/g, "").split(":").length - 1;
  if (members(raw) !== members(JSON.stringify(parsed))) throw new ReadError("invalid_response");
  return parsed;
}

// Direct numeric loopback connection. No environment proxy, DNS, redirects or
// incoming headers. A single deadline covers headers and streamed bodies.
type Operation = { path: ReadPath; body?: never } | { path: "/v1/runs"; body: string }
  | { path: "/v1/reports/inspect" | "/v1/reports/replay"; body: Buffer };

function reportError(data:unknown):Failure {
  const code = record(data) ? data.code : null;
  if (code === "replay_mismatch") return "report_mismatch";
  if (code === "unsupported_report_version" || code === "unsupported_trace_version"
    || code === "unsupported_evaluator_version") return "report_unsupported";
  return "report_invalid";
}

function send(port: number, {path, body}: Operation, token: string | undefined, signal: AbortSignal) {
  const submitting = path === "/v1/runs";
  const upload = path.startsWith("/v1/reports/");
  const download = path.endsWith("/report");
  const evidence = path.endsWith("/evidence");
  return new Promise<{ data: unknown; status: number; raw: Buffer }>((resolve, reject) => {
    const req = request({
      hostname: "127.0.0.1", port, path, signal, agent: false, maxHeaderSize: 8192,
      method: body !== undefined ? "POST" : "GET",
      headers: {
        ...(token && path.startsWith("/v1/") ? { Authorization: "Bearer " + token } : {}),
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      },
    }, async response => {
      try {
        const status = response.statusCode;
        const limit = status === 200 && (download || evidence || upload) ? 16 * 1024 * 1024
          : submitting || path === sample ? 256 * 1024 : MAX_BYTES;
        if (status === 401 || status === 403) throw new ReadError("unauthorized");
        if (status === 404) throw new ReadError("missing");
        if (status === 409) throw new ReadError(download ? "report_unavailable" : "conflict");
        if (status === 422 && !upload) throw new ReadError("invalid");
        if (status === 503 && upload) throw new ReadError("verification_unavailable");
        if (status === 503 && !submitting && !evidence) throw new ReadError(path.startsWith("/v1/dashboard/") ? "evidence" : "not_ready");
        if ((status !== 200 && !(submitting && (status === 202 || status === 503))
          && !(upload && status === 422) && !(evidence && status === 503))
          || response.headers["content-type"]?.split(";")[0]?.trim() !== "application/json"
          || Number(response.headers["content-length"]) > limit) throw new ReadError("invalid_response");
        let size = 0;
        const chunks: Buffer[] = [];
        for await (const chunk of response) {
          size += chunk.length;
          if (size > limit) throw new ReadError("invalid_response");
          chunks.push(chunk);
        }
        const raw = Buffer.concat(chunks);
        const data = parseBody(raw);
        if (status === 422) throw new ReadError(reportError(data));
        if (status === 503 && evidence) throw new ReadError(record(data) && data.code === "missing_evidence_reference"
          ? "missing_reference" : "evidence");
        if (status === 503) throw new ReadError(record(data) && data.code === "runner_busy" ? "busy" : "not_ready");
        resolve({data, status, raw});
      } catch (error) {
        reject(error instanceof ReadError ? error : new ReadError("invalid_response"));
      } finally {
        response.destroy();
      }
    });
    req.once("upgrade", (_, socket) => {
      socket.destroy();
      reject(new ReadError("invalid_response"));
    });
    req.on("error", () => reject(new ReadError("unavailable")));
    req.end(body);
  });
}

function connection() {
  if (isDemo) return {port:8000, token:undefined};
  const origin = process.env.AGENTPROOF_BASE_URL ?? "http://127.0.0.1:8000";
  const port = Number(/^http:\/\/127\.0\.0\.1:([1-9]\d{0,4})\/?$/.exec(origin)?.[1]);
  const token = process.env.AGENTPROOF_API_TOKEN;
  if (!port || port > 65535 || !token || token.length > 512 || !/^[A-Za-z0-9._~+/-]+=*$/.test(token))
    throw new ReadError("configuration");
  return {port, token};
}

function demoRead(path:string) {
  if (paths.some(read => read === path) || path === sample
    || path === "/v1/dashboard/runs?limit=5" || path === "/v1/dashboard/runs?limit=5&totals=false") return true;
  const match = /^\/v1\/dashboard\/runs\/([^/]+)(?:\/evidence)?$/.exec(path);
  return !!match?.[1] && uuid.test(match[1]);
}

export function backend(timeoutMs = 5000) {
  const {port, token} = connection();
  const signal = AbortSignal.timeout(timeoutMs);
  return async (operation: Operation) => {
    if (isDemo ? operation.body !== undefined || !demoRead(operation.path) : operation.path === sample)
      throw new ReadError("denied");
    try {
      return await send(port, operation, token, signal);
    } catch (error) {
      if (signal.aborted) throw new ReadError("timeout");
      throw error;
    }
  };
}

export async function probe(timeoutMs = 5000): Promise<Connection> {
  try {
    const call = backend(timeoutMs);
    for (const [path, status] of [[paths[0], "ok"], [paths[1], "ready"]] as const) {
      const {data: result} = await call({path});
      if (!record(result) || result.status !== status) throw new ReadError("invalid_response");
    }
    const {data: page} = await call({path: paths[2]});
    if (!isPage(page)) throw new ReadError("invalid_response");
    return { status: "connected", hasRuns: page.items.length === 1 };
  } catch (error) {
    return { status: "error", code: error instanceof ReadError ? error.code : "unavailable" };
  }
}
