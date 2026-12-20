import { backend, parseBody } from "../../../lib/server/backend";
import { failure, guard, handled, reply } from "../../../lib/server/boundary";
import { object, isPage, validId, validCursor } from "../../../lib/runs";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const denied = guard(request, "page");
  if (denied) return denied;
  const query = new URL(request.url).searchParams;
  const cursor = query.get("cursor");
  if ([...query.keys()].some(key => !["cursor","totals"].includes(key) || query.getAll(key).length !== 1)
    || (cursor !== null && !validCursor(cursor))
    || (query.has("totals") && query.get("totals") !== "false")) return failure("invalid");
  const params = new URLSearchParams({limit:"5"});
  if (cursor) params.set("cursor", cursor);
  if (query.has("totals")) params.set("totals", "false");
  try {
    const {data} = await backend(10000)({path: `/v1/dashboard/runs?${params}`});
    if (!isPage(data) || (!cursor && (data.items.length !== Math.min(data.total, 5)
      || (data.total > 5) !== !!data.next_cursor)) || (cursor && cursor === data.next_cursor))
      return failure("invalid_response");
    return reply(data);
  } catch (error) {
    return handled(error);
  }
}

const MAX_INPUT = 256;
async function readSubmission(request: Request) {
  const reader = request.body?.getReader();
  if (!reader) return null;
  let expired = false;
  const timer = setTimeout(() => { expired = true; void reader.cancel().catch(() => undefined); }, 3000);
  const chunks: Buffer[] = [];
  let size = 0;
  try {
    while (true) {
      const {value, done} = await reader.read();
      if (expired) return failure("timeout", 408);
      if (done) break;
      size += value.length;
      if (size > MAX_INPUT) {
        void reader.cancel().catch(() => undefined);
        return failure("invalid", 413);
      }
      chunks.push(Buffer.from(value));
    }
    return parseBody(Buffer.concat(chunks));
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export async function POST(request: Request) {
  const denied = guard(request, "submit");
  if (denied) return denied;
  const h = request.headers;
  if (h.get("content-type") !== "application/json" || h.has("content-encoding")) return failure("invalid",415);
  if (Number(h.get("content-length")) > MAX_INPUT) return failure("invalid",413);
  const input = await readSubmission(request);
  if (input instanceof Response) return input;
  if (!object(input) || Object.keys(input).length !== 2 || !validId(input.request_key)
    || (input.fixture !== "reference" && input.fixture !== "faulty")) return failure("invalid");
  try {
    const call = backend();
    const {data: fixtures} = await call({path:"/v1/dashboard/fixtures"});
    const pins = object(fixtures) && fixtures[input.fixture];
    if (!object(pins) || !validId(pins.agent_version_id) ||
      !validId(pins.suite_revision_id) || !validId(pins.policy_revision_id)) return failure("invalid_response");
    const body = JSON.stringify({
      request_key: input.request_key, agent_version_id: pins.agent_version_id,
      suite_revision_id: pins.suite_revision_id, policy_revision_id: pins.policy_revision_id,
    });
    const {status,data} = await call({path:"/v1/runs", body});
    if (!object(data) || !validId(data.id) || data.agent_version_id !== pins.agent_version_id
      || data.suite_revision_id !== pins.suite_revision_id || data.policy_revision_id !== pins.policy_revision_id
      || typeof data.state !== "string"
      || (status === 202 ? data.state !== "running" : !["finalized","execution_error","abandoned"].includes(data.state)))
      return failure("invalid_response");
    return reply({id:data.id},status);
  } catch (error) {
    return handled(error);
  }
}
