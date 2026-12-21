import { isDemo } from "../../../lib/mode";
import { isInspection } from "../../../lib/reports";
import { backend } from "../../../lib/server/backend";
import { failure, guard, handled, reply } from "../../../lib/server/boundary";

export async function GET(request: Request) {
  if (!isDemo) return failure("missing");
  const denied = guard(request);
  if (denied) return denied;
  try {
    const {data} = await backend()({path:"/v1/demo/sample"});
    if (!isInspection(data) || !data.sealed || data.original.status !== "block")
      return failure("invalid_response");
    return reply(data);
  } catch (error) {
    return handled(error);
  }
}
