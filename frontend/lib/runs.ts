export type Pin = { key: string; revision: string };
export type Verdict = "pass" | "block" | "incomplete";
export type Run = {
  id: string;
  created_at: string;
  finished_at: string | null;
  agent: Pin;
  suite: Pin;
  policy: Pin;
  state: "running" | "finalized" | "execution_error" | "abandoned";
  decision_status: Verdict | null;
  score_bps: number | null;
};
export type Totals = Record<Verdict | "undecided", number>;
export type Page = { items: Run[]; total: number; verdicts: Totals | null; next_cursor: string | null };
export type Submission = { fixture: "reference" | "faulty"; request_key: string };

export const uuid = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;
const identifier = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/;
export function object(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}
export function validId(value: unknown): value is string {
  return typeof value === "string" && uuid.test(value);
}
function timestamp(value: unknown): value is string {
  return typeof value === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value)
    && Number.isFinite(Date.parse(value)) && Number(value.slice(11,13)) < 24
    && new Date(value.slice(0,10)).toISOString().slice(0,10) === value.slice(0,10);
}
export function validCursor(value: unknown): value is string {
  if (typeof value !== "string" || value.length > 512) return false;
  const parts = value.split("|");
  return parts.length === 2 && timestamp(parts[0]) && validId(parts[1]);
}
function pin(value: unknown): value is Pin {
  return object(value) && Object.keys(value).length === 2
    && typeof value.key === "string" && /^[a-z][a-z0-9-]{0,63}$/.test(value.key)
    && typeof value.revision === "string" && identifier.test(value.revision);
}
function count(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}
export function isRun(value: unknown): value is Run {
  if (!object(value) || Object.keys(value).length !== 9 || !validId(value.id)
    || !timestamp(value.created_at) || !(value.finished_at === null || timestamp(value.finished_at))
    || !pin(value.agent) || !pin(value.suite) || !pin(value.policy)
    || typeof value.state !== "string" || !["running","finalized","execution_error","abandoned"].includes(value.state)) return false;
  if ((value.state === "running") !== (value.finished_at === null)) return false;
  if (value.decision_status === null) return value.score_bps === null;
  if (value.state !== "finalized") return false;
  if (value.decision_status === "incomplete") return value.score_bps === null;
  return (value.decision_status === "pass" || value.decision_status === "block")
    && count(value.score_bps) && value.score_bps <= 10000;
}
export function isPage(value: unknown): value is Page {
  if (!object(value) || Object.keys(value).length !== 4 || !count(value.total) ||
    !Array.isArray(value.items) || value.items.length > Math.min(value.total,5) ||
    !value.items.every(isRun) || new Set(value.items.map(row => row.id)).size !== value.items.length ||
    !(value.next_cursor === null || (value.items.length === 5 && validCursor(value.next_cursor)))) return false;
  const v = value.verdicts;
  if (v === null) return true;
  if (!object(v) || Object.keys(v).length !== 4 || !count(v.pass) || !count(v.block)
    || !count(v.incomplete) || !count(v.undecided)
    || v.pass + v.block + v.incomplete + v.undecided !== value.total) return false;
  return Object.entries(v).every(([key, n]) =>
    value.items instanceof Array && value.items.filter(row => (row.decision_status ?? "undecided") === key).length <= Number(n));
}
