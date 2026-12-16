export const messages = {
  configuration: "Check the dashboard’s local API address and owner token.",
  unauthorized: "The API rejected the dashboard’s owner token.",
  unavailable: "The local API could not be reached. Check that it is running.",
  not_ready: "The local service is unavailable. Check the runner and database.",
  invalid_response: "The API returned an unexpected response.",
  timeout: "The connection check timed out.",
  denied: "Open the dashboard directly on its loopback address.",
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
