"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { ClipboardCheck, Download, FileJson, Fingerprint, RotateCcw, ShieldCheck, Upload } from "lucide-react";
import { isConnection, messages } from "../lib/connection";
import { validId } from "../lib/runs";
import { isInspection, isReplay, REPORT_LIMIT, type Inspection, type Replay } from "../lib/reports";
import type { Decision, Finding } from "../lib/evidence";
import { RunPicker, useEvidence } from "./investigate";
import { Verdict } from "./run-table";
import { isDemo } from "../lib/mode";
import { DataNotice, useResource } from "./run-data";

async function errorText(response:Response) {
  const data:unknown = await response.json();
  return isConnection(data) && data.status === "error" ? messages[data.code] : messages.invalid_response;
}

function Export({id}:{id:string}) {
  const {result,retry} = useEvidence(id);
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState("");
  async function download() {
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/runs/"+id+"/report",{
        credentials:"omit",cache:"no-store",redirect:"error",signal:AbortSignal.timeout(35000),
      });
      if (!response.ok) return setError(await errorText(response));
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await response.blob());
      link.download = id+".agentproof.json";
      link.click();
      setTimeout(()=>URL.revokeObjectURL(link.href),30000);
    } catch {
      setError("Download unavailable. Check the API and try again.");
    } finally { setBusy(false); }
  }
  if (!id) return <p>Select a packaged blocked or incomplete execution to download its recorded evidence.</p>;
  if (!result) return <p role="status">Checking export eligibility…</p>;
  if ("error" in result) return <p role="alert">{messages[result.error]} <button className="inner-link" onClick={retry}>Retry</button></p>;
  const {run,exportable} = result.data;
  return <>
    <div className="flex items-center gap-3 flex-wrap"><Verdict run={run}/><span>{run.agent.key} · {run.agent.revision}</span></div>
    {exportable ? <button className="btn" disabled={busy} onClick={download}><Download size={16}/>
      {busy ? "Preparing…" : "Download report"}</button> : <p>{messages.report_unavailable}</p>}
    {error && <p role="alert">{error}</p>}
  </>;
}

function FindingDetail({item}:{item:Finding}) {
  return <div>
    <b>{item.check_id} · {item.outcome}</b>
    <p>{item.case_id ?? "Suite"} · {item.critical ? "Critical" : "Non-critical"} · {item.code}</p>
    <code>{[...item.event_refs.map(r=>r.case_id+" #"+r.seq),...item.source_refs].join(" · ") || "No references"}</code>
  </div>;
}

function Result({report,replay}:{report:Inspection;replay?:Replay}) {
  const [page,setPage] = useState(0);
  const first = page*8;
  // Problems first. Both decisions keep the same recorded order, so an index pairs them.
  const items = report.original.findings;
  const order = [true,false].flatMap(open=>items.flatMap((f,i)=>(f.outcome !== "pass") === open ? [i] : []));
  const rows = order.map(i=>[i,items[i]!] as const);
  const decisions:[string,Decision,string][] = [["Recorded",report.original,report.decision_digest]];
  if (replay) decisions.push(["Reproduced",replay.decision,replay.reproduced_decision_digest]);
  return <section className="panel inspection">
    <h2 className="panel-title"><ShieldCheck size={18}/>Report inspection
      <span className="ml-auto text-emerald-300 text-xs" role="status">{replay ? "Replay reproduced" : "Integrity verified"}</span>
    </h2>
    <div className="rp-body">
      <div className="rp-pins">
        <span>Report v{report.schema_version} · Engine {report.engine_version}</span>
        {[report.agent,report.suite,report.policy].map((pin,i)=>
          <span key={i}>{["Agent","Suite","Policy"][i]} <b>{pin.key} · {pin.revision}</b></span>)}
        <span>Trace v{report.trace_schema_version} · {report.event_count} events · {report.sealed ? "Sealed" : "Unsealed prefix"}</span>
      </div>
      {(!report.sealed || report.original.status==="incomplete") &&
        <p className="text-amber-300">Incomplete evidence. Reproducing this decision does not complete the trace.</p>}
      <div className="flex gap-2 items-start"><Fingerprint size={18} className="text-blue-300"/>
        <div>Content digest<code>{report.payload_digest}</code></div>
      </div>
      <div className="rp-pair">
        {decisions.map(([label,d,hash])=><div key={label} className="rp-decision">
          <h3>{label} decision</h3>
          <div className="flex flex-wrap items-center gap-3"><strong className={"verdict "+d.status}>
            {d.status==="block" ? "BLOCKED" : d.status.toUpperCase()}</strong>
            <b>{d.score_bps===null ? "No score" : d.score_bps/100+"%"}</b> · {d.findings.length} findings
          </div>
          <code>{hash}</code>
        </div>)}
      </div>
      <p>SHA-256 checks content integrity. It cannot establish who created the report. The portable format omits local run IDs and timestamps.</p>
      <h3>Findings and evidence</h3>
      {!rows.length && <p>No findings recorded.</p>}
      {rows.slice(first,first+8).map(([i,row])=><div key={i} className="rp-pair rp-row">
        <div><small>Recorded</small><FindingDetail item={row}/></div>
        {replay && <div><small>Reproduced</small><FindingDetail item={replay.decision.findings[i]!}/></div>}
      </div>)}
      {rows.length>8 && <div className="flex items-center gap-3">
        <button className="btn" disabled={!page} onClick={()=>setPage(page-1)}>Previous</button>
        <span>{page+1} / {Math.ceil(rows.length/8)}</span>
        <button className="btn" disabled={first+8>=rows.length} onClick={()=>setPage(page+1)}>Next</button>
      </div>}
    </div>
  </section>;
}

function ImportReport() {
  const [file,setFile] = useState<File>();
  const [inspection,setInspection] = useState<Inspection>();
  const [replay,setReplay] = useState<Replay>();
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  function choose(value?:File) {
    setInspection(undefined);
    setReplay(undefined);
    setFile(undefined);
    setError("");
    if (!value) return;
    if (value.size>REPORT_LIMIT) return setError(messages.too_large);
    if (!value.size || !/\.json$/i.test(value.name) || (value.type && value.type!=="application/json"))
      return setError("Choose a non-empty JSON report.");
    setFile(value);
  }
  async function verify() {
    if (!file || busy) return;
    const action = inspection ? "replay" : "inspect";
    setBusy(true);
    setError("");
    setReplay(undefined);
    try {
      const response = await fetch("/api/reports/"+action,{
        method:"POST",signal:AbortSignal.timeout(48000),cache:"no-store",credentials:"omit",redirect:"error",
        headers:{"Content-Type":"application/json","X-AgentProof-Action":action},body:file,
      });
      if (!response.ok) return setError(await errorText(response));
      const data:unknown = await response.json();
      if (!inspection && isInspection(data)) setInspection(data);
      else if (inspection && isReplay(data)) {
        if (data.payload_digest !== inspection.payload_digest || data.original_decision_digest !== inspection.decision_digest
          || data.reproduced_decision_digest !== inspection.decision_digest
          || data.decision.findings.length !== inspection.original.findings.length) return setError(messages.report_mismatch);
        setReplay(data);
      } else setError(messages.invalid_response);
    } catch {
      setError(messages.verification_unavailable);
    } finally { setBusy(false); }
  }
  return <>
    <section className="panel">
      <h2 className="panel-title"><Upload size={18}/>Import and replay</h2>
      <div className="rp-body">
        <label className="rp-file">
          <FileJson size={25}/>
          <span>{file ? "Replace report" : "Choose report"}<small>{file ? file.name : "JSON file · Up to 16 MiB"}</small></span>
          <input type="file" aria-label="Choose report" accept=".json,application/json" disabled={busy}
            onChange={event=>{choose(event.target.files?.[0]);event.target.value="";}}/>
        </label>
        <p>Verification replays the file locally without starting an agent or saving a run.</p>
        {error && <p role="alert">{error}</p>}
        {file && <div className="flex flex-wrap gap-3">
          <button className="btn primary" disabled={busy} onClick={verify}>
            {inspection ? <RotateCcw size={16}/> : <ShieldCheck size={16}/>}
            {busy ? "Verifying…" : inspection ? "Replay offline" : "Verify report"}
          </button>
          <button className="btn" disabled={busy} onClick={()=>choose()}>Clear</button>
        </div>}
      </div>
    </section>
    {inspection && <Result report={inspection} replay={replay}/>}
  </>;
}

const fixed = () => false;

function Record({report}:{report:Inspection}) {
  const {original,decision_digest,event_count} = report;
  return <section className="panel" aria-label="Verification record">
    <h2 className="panel-title"><ClipboardCheck size={18}/>Faulty sample report</h2>
    <dl className="facts">
      <div><dt>Contents</dt><dd data-good="true">Match the SHA-256 digest</dd></div>
      <div><dt>Trace</dt><dd data-good={report.sealed}>{event_count} events · {report.sealed ? "Sealed" : "Unsealed"}</dd></div>
      <div><dt>Replay at build time</dt><dd data-good="true">Same decision digest</dd></div>
      <div><dt>Recorded decision</dt><dd>{original.status === "block" ? "Blocked" : original.status} · {original.score_bps === null ? "no score" : original.score_bps/100+"%"}</dd></div>
      <div><dt>Decision digest</dt><dd><code title={decision_digest}>{decision_digest.slice(0,19)}…</code></dd></div>
    </dl>
  </section>;
}

function OfflineReplay() {
  return <section className="panel" aria-label="Offline replay">
    <h2 className="panel-title"><RotateCcw size={18}/>Offline replay</h2>
    <div className="rp-body">
      <p>Replay evaluates the recorded events again and compares the new decision with the saved one. It never starts the agent.
        A changed report fails the check.</p>
      <p>Replay, export and upload are switched off in this demo. To replay a report on your own computer, run these from the repository:</p>
      <pre className="rp-code" tabIndex={0} aria-label="Replay commands">{"uv run --locked agentproof run --fixture faulty \\\n  --report-out failure.agentproof.json --json\nuv run --locked agentproof replay \\\n  failure.agentproof.json --json"}</pre>
    </div>
  </section>;
}

function SampleReport() {
  const {result,retry} = useResource("/api/sample",isInspection,fixed);
  return <>
    <div className="title"><h1>Reports and replay</h1>
      <p>A portable report from the blocked Faulty run, with the record of how it was checked.</p>
    </div>
    {!result || "error" in result ? <DataNotice result={result} retry={retry}/> :
      <div className="rp-grid">
        <Record report={result.data}/>
        <OfflineReplay/>
        <Result report={result.data}/>
      </div>}
  </>;
}

function LocalReports() {
  const query = useSearchParams(), router = useRouter();
  const selected = query.get("id");
  const id = validId(selected) && query.getAll("id").length === 1 ? selected : "";
  return <>
    <div className="title"><h1>Portable reports</h1><p>Export a failure or verify a saved decision against its recorded evidence.</p></div>
    <div className="rp-grid">
      <section className="panel">
        <h2 className="panel-title"><Download size={18}/>Export a run</h2>
        <div className="rp-body">
          <RunPicker value={id} label="Recorded run" onChange={value=>router.replace(value ? "/reports?id="+value : "/reports")}/>
          {selected && !id && <p role="alert">Invalid run ID.</p>}
          <Export key={id} id={id}/>
        </div>
      </section>
      <ImportReport/>
    </div>
  </>;
}

export function Reports() {
  return isDemo ? <SampleReport/> : <LocalReports/>;
}
