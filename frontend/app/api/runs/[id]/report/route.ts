import { backend } from "../../../../../lib/server/backend";
import { failure, guard, handled } from "../../../../../lib/server/boundary";
import { object, validId } from "../../../../../lib/runs";
import { digest, isDecision } from "../../../../../lib/evidence";
import { isDemo } from "../../../../../lib/mode";

export async function GET(request:Request,{params}:{params:Promise<{id:string}>}) {
  if (isDemo) return failure("denied");
  const denied = guard(request);
  if (denied) return denied;
  const {id} = await params;
  if (!validId(id)) return failure("invalid");
  try {
    const {data,raw} = await backend(30000)({path:`/v1/runs/${id}/report`});
    if (!object(data) || Object.keys(data).length !== 3 || data.schema_version !== 1 || !digest(data.payload_digest)
      || !object(data.payload) || Object.keys(data.payload).length !== 3 || !object(data.payload.manifest)
      || !object(data.payload.trace) || !isDecision(data.payload.expected_decision)
      || data.payload.expected_decision.status === "pass") return failure("invalid_response");
    return new Response(new Uint8Array(raw), { headers:{
      "Content-Type":"application/json","Cache-Control":"no-store",
      "Content-Disposition":`attachment; filename="${id}.agentproof.json"`,
    }});
  } catch (error) {
    return handled(error);
  }
}
