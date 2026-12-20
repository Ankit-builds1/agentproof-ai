import Link from "next/link";
import { Ban, CheckCircle2, ChevronRight, CircleDashed, CircleHelp } from "lucide-react";
import type { Run } from "../lib/runs";

export const states = {running:"Running",finalized:"Completed",execution_error:"Failed",abandoned:"Abandoned"};
const outcomes = {pass:"Passed",block:"Blocked",incomplete:"Incomplete"};
export function score(run:Run) {
  return run.score_bps === null ? "—" : (run.score_bps / 100) + "%";
}
export function Verdict({run}:{run:Run}) {
  const key = run.decision_status;
  const Icon = key === "pass" ? CheckCircle2 : key === "block" ? Ban : key === "incomplete" ? CircleDashed : CircleHelp;
  return <span className={"verdict " + (key ?? "undecided")}>
    <Icon size={14}/>{key ? outcomes[key] : run.state === "running" ? "Pending" : "No decision"}
  </span>;
}
export function State({run}:{run:Run}) {
  return <span className={"lifecycle "+run.state}><i/>{states[run.state]}</span>;
}
export function Stamp({value}:{value:string}) {
  return <time dateTime={value} title={value}>{new Date(value).toLocaleString("en-GB",{
    day:"numeric", month:"short", hour:"2-digit", minute:"2-digit",second:"2-digit",
  })}</time>;
}

export function RunTable({rows}:{rows:Run[]}) {
  return <table className="run-table" aria-label="Executions">
    <thead><tr>
      <th>Run ID / local time</th><th>Agent</th><th>Suite / policy</th>
      <th>Status</th><th>Verdict</th><th>Score</th><th aria-label="Open"/>
    </tr></thead>
    <tbody>{rows.map(run => <tr key={run.id}>
      <td><Link className="run-link" href={"/runs/"+run.id} title={run.id} aria-label={"Open run "+run.id}>
        {run.id.slice(0,8)}</Link><small><Stamp value={run.created_at}/></small>
      </td>
      <td><b>{run.agent.key}</b><small>{run.agent.revision}</small></td>
      <td>{run.suite.key} <span>v{run.suite.revision}</span>
        <small>{run.policy.key} v{run.policy.revision}</small></td>
      <td><State run={run}/></td><td><Verdict run={run}/></td>
      <td className="font-mono">{score(run)}</td><td><ChevronRight size={16}/></td>
    </tr>)}</tbody>
  </table>;
}
