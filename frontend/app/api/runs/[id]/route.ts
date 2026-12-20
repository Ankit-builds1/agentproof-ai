import { backend } from "../../../../lib/server/backend";
import { failure, guard, handled, reply } from "../../../../lib/server/boundary";
import { isRun, validId } from "../../../../lib/runs";

export async function GET(request: Request, {params}: {params: Promise<{id:string}>}) {
  const denied = guard(request);
  if (denied) return denied;
  const {id} = await params;
  if (!validId(id)) return failure("invalid");
  try {
    const {data} = await backend()({path: `/v1/dashboard/runs/${id}`});
    return isRun(data) && data.id === id.toLowerCase() ? reply(data) : failure("invalid_response");
  } catch (error) {
    return handled(error);
  }
}
