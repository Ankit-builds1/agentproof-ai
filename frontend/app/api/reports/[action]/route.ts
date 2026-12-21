import { isDeepStrictEqual } from "node:util";
import { backend } from "../../../../lib/server/backend";
import { failure, guard, handled, readJsonBytes, reply } from "../../../../lib/server/boundary";
import { describe, reproduction } from "../../../../lib/server/reports";
import { REPORT_LIMIT } from "../../../../lib/reports";
import { object } from "../../../../lib/runs";

export async function POST(request:Request, {params}:{params:Promise<{action:string}>}) {
  const {action} = await params;
  if (action !== "inspect" && action !== "replay") return failure("invalid");
  const denied = guard(request,action);
  if (denied) return denied;
  const body = await readJsonBytes(request,REPORT_LIMIT,15000,true);
  if (body instanceof Response) return body;
  try {
    const {data} = await backend(30000)({path:`/v1/reports/${action}`,body});
    // Python's integer parser normalizes -0 to 0. Only normalize the verified comparison copy.
    const report:unknown = JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(body),
      (_,value:unknown)=>value === 0 ? 0 : value);
    if (action === "inspect") {
      const result = describe(report,data);
      return result ? reply(result) : failure("invalid_response");
    }
    const result = reproduction(data);
    if (!result) return failure("invalid_response");
    if (!object(report) || !object(report.payload) || result.payload_digest !== report.payload_digest
      || result.original_decision_digest !== result.reproduced_decision_digest
      || !isDeepStrictEqual(report.payload.expected_decision,result.decision)) return failure("report_mismatch");
    return reply(result);
  } catch (error) {
    return handled(error);
  }
}
