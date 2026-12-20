import { probe } from "../../../lib/server/backend";
import { failure, guard, reply } from "../../../lib/server/boundary";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const denied = guard(request);
  if (denied) return denied;
  const result = await probe();
  return result.status === "connected" ? reply(result) : failure(result.code);
}
