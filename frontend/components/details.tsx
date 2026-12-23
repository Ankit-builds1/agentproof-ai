"use client";

import { ArrowLeft, Workflow, GitCompare, Files, ClipboardCheck } from "lucide-react";
import Link from "next/link";
import { DataNotice, useRun } from "./run-data";
import { isDemo } from "../lib/mode";
import { score, State, Verdict } from "./run-table";

export function Details({id}:{id:string}) {
  const {result,retry} = useRun(id);
  const run = result && "data" in result ? result.data : null;
  return <>
    <Link className="inner-link" href="/runs"><ArrowLeft size={15}/>All runs</Link>
    <div className="title run-title flex justify-between gap-3 mt-5">
      <div><h1>Run details</h1><p className="font-mono break-all">{id}</p></div>
      <button className="btn" disabled={!result} onClick={retry}>Refresh</button>
    </div>
    {!result || "error" in result ? <DataNotice result={result} retry={retry}/> : null}
    {run && <section className="panel">
      <div className="panel-title">Execution summary</div>
      <dl className="detail-grid">
        <div><dt>Status</dt><dd><State run={run}/></dd></div>
        <div><dt>Release verdict</dt><dd><Verdict run={run}/></dd></div>
        <div><dt>Score</dt><dd>{score(run)}</dd></div>
        {(["agent","suite","policy"] as const).map(key =>
          <div key={key}><dt>{key}</dt><dd>{run[key].key} · {run[key].revision}</dd></div>)}
        <div><dt>Started</dt><dd>{new Date(run.created_at).toLocaleString()}</dd></div>
        <div><dt>Finished</dt><dd>{run.finished_at ? new Date(run.finished_at).toLocaleString() : "—"}</dd></div>
      </dl>
      <div className="flex flex-wrap gap-3 px-6 pb-6">
        <Link className="btn primary" href={"/trace?id="+id}><Workflow size={16}/>Explore trace</Link>
        {run.decision_status && <Link className="btn" href={"/findings?id="+id}><ClipboardCheck size={16}/>Findings</Link>}
        <Link className="btn" href={"/compare?left="+id}><GitCompare size={16}/>Compare runs</Link>
        {!isDemo && <Link className="btn" href={"/reports?id="+id}><Files size={16}/>Portable report</Link>}
        {isDemo && run.decision_status === "block" && <Link className="btn" href="/reports"><Files size={16}/>Sample report</Link>}
      </div>
      {run.state === "running" && <p role="status" className="px-6 pb-6">Waiting for the runner. Automatic checks stop after 75 seconds. Refresh to resume.</p>}
      {run.state !== "running" && !run.decision_status && <p className="px-6 pb-6">No verified decision is available for this execution.</p>}
    </section>}
  </>;
}
