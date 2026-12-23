import { isDemo, isStatic } from "./mode";

export const messages = {
  configuration: isDemo ? "The demo is misconfigured." : "Check the dashboard’s local API address and owner token.",
  unauthorized: isDemo ? "The demo denied access." : "The API rejected the dashboard’s owner token.",
  unavailable: isDemo ? "The demo could not be reached." : "The local API could not be reached. Check that it is running.",
  not_ready: isDemo ? "The demo snapshot is unavailable." : "The local service is unavailable. Check the runner and database.",
  invalid_response: isStatic ? "A recorded file could not be read." : "The API returned an unexpected response.",
  timeout: "The request timed out. Try again.",
  missing_reference: "A finding refers to missing evidence. This record cannot be verified.",
  report_unavailable: "Only packaged blocked or incomplete runs with recorded traces can be exported.",
  report_invalid: "Invalid report. Check the JSON, required fields, trace and digests.",
  report_mismatch: "Replay mismatch. The recorded decision differs from the recomputed decision.",
  report_unsupported: "Unsupported report, trace or evaluator version. Use a matching AgentProof release.",
  verification_unavailable: "Verification unavailable. Check the local API and try again.",
  too_large: "Report exceeds the 16 MiB limit.",
  denied: isDemo ? "Open the demo directly on its public address." : "Open the dashboard directly on its loopback address.",
  invalid: "Check the selected fixture or run and try again.",
  conflict: "This request key is already in use with other inputs.",
  missing: "This run or fixture could not be found.",
  busy: "Another fixture is running. Retry when it finishes.",
  evidence: isDemo ? "The demo records could not be verified." : "Run data could not be verified. Check the local API and storage.",
} as const;

export type Failure = keyof typeof messages;
export type Connection =
  | { status: "connected"; hasRuns: boolean }
  | { status: "error"; code: Failure };

export function isConnection(value: unknown): value is Connection {
  if (!value || typeof value !== "object" || !("status" in value)) return false;
  if (value.status === "connected") return "hasRuns" in value && typeof value.hasRuns === "boolean";
  return value.status === "error" && "code" in value && typeof value.code === "string"
    && Object.hasOwn(messages, value.code);
}
