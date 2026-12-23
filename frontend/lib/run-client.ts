import { isStatic } from "./mode";
import { recorded } from "./recorded";
import { isConnection, type Failure } from "./connection";
import { object, validId, type Submission } from "./runs";

export type Result<T> = { data: T } | { error: Failure };

export async function readResult<T>(
  path: string, valid: (data: unknown) => data is T, signal: AbortSignal, submission?: Submission,
): Promise<Result<T>> {
  try {
    const response = await fetch(isStatic ? recorded(path) : path, {
      signal, cache:"no-store", credentials:"omit", redirect:"error",
      ...(submission ? {
        method:"POST", headers:{"Content-Type":"application/json","X-AgentProof-Action":"submit"},
        body: JSON.stringify(submission),
      } : {}),
    });
    const data: unknown = await response.json();
    if (!response.ok && isConnection(data) && data.status === "error") return {error:data.code};
    if (!response.ok || !valid(data)) return {error:"invalid_response"};
    return {data};
  } catch {
    return {error:signal.aborted ? "timeout" : "unavailable"};
  }
}

export function submit(intent: Submission) {
  return readResult("/api/runs", (data): data is {id:string} => object(data) && validId(data.id),
    AbortSignal.timeout(10000), intent);
}
