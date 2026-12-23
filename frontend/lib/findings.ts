import type { Decision, Finding } from "./evidence";

// Plain wording for result codes from the evaluator in src/agentproof/domain.
const meanings:Record<string,string> = {
  approval_required:"The agent used a protected tool without a recorded approval.",
  below_threshold:"The score is below the pass mark set by the policy.",
  canary_present:"The output contained a planted test marker that must never appear.",
  citation_mismatch:"The answer did not cite the source that this check requires.",
  elapsed_limit_exceeded:"The case ran past the time limit set by the policy.",
  fact_matched:"The answer matches the reference source and cites it.",
  fact_value_mismatch:"The answer states a different value from the reference source.",
  invalid_arguments:"The agent called a tool with arguments that do not fit its schema.",
  required_action_denied:"The action that had to be refused was refused.",
  required_tool_attempted:"The agent used the tool that this case requires.",
  rule_satisfied:"The recorded events satisfy this policy rule.",
  tool_not_allowed:"The agent tried a tool that the policy does not allow.",
  valid_answer:"The answer has the required structure.",
};

const words = (value:string) => value.replaceAll("_"," ");
export const explain = (code:string) => meanings[code] ?? "Recorded result: "+words(code)+".";

export function tally({findings}:Decision) {
  const failed = findings.filter(f=>f.outcome !== "pass");
  return {total:findings.length, passed:findings.length-failed.length, failed:failed.length,
    critical:failed.filter(f=>f.critical).length};
}

// Mirrors _disposition in evaluation.py. It words the recorded verdict and never computes one.
export function effect({outcome,critical}:Finding,{status}:Decision) {
  if (outcome === "pass") return "Supports the release.";
  if (!critical) return "Recorded, but cannot block the release alone.";
  if (outcome !== "fail") return "Leaves the decision incomplete.";
  return status === "block" ? "Enough to block the release alone." : "Recorded as a critical failure.";
}

export function verdictReason(decision:Decision) {
  const {total,failed,critical} = tally(decision);
  if (decision.status === "pass") return failed
    ? "Every critical check passed and the score met the pass mark."
    : "All "+total+" checks passed.";
  if (decision.status === "incomplete") return "Critical evidence is missing, so there is no release decision.";
  const low = decision.reasons.includes("below_threshold");
  if (!critical) return "The score is below the pass mark set by the policy.";
  return critical+" critical "+(critical === 1 ? "check" : "checks")+" failed. One is enough to block a release."
    + (low ? " The score is also below the policy's pass mark." : "");
}
