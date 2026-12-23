"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { isDemo } from "../lib/mode";
import {
  ArrowDownRight, ChevronDown, CircleDot, FileJson, GitCompare, ListChecks,
  ListTree, Search, ShieldCheck, ShieldQuestion, Wrench,
} from "lucide-react";
import type { Evidence, EventRef, Finding, TraceEvent } from "../lib/evidence";
import { RunPicker, useEvidence, useSelectedRun } from "./investigate";
import { DataNotice } from "./run-data";
import { score, Stamp, State, Verdict } from "./run-table";

const eventKey = ({case_id, seq}: EventRef) => case_id + " #" + seq;
const words = (value: string) => value.replaceAll("_", " ");
const pageSize = 20;

function summary({facts, event_type}: TraceEvent) {
  switch (event_type) {
    case "tool_decision": return facts.allowed ? "Allowed" : "Denied";
    case "tool_outcome": return facts.result;
    case "tool_attempt": return facts.arguments_valid ? "Valid arguments" : "Invalid arguments";
    case "case_finished": return String(facts.status).replaceAll("_", " ");
    case "answer_checked": return facts.schema_valid ? "Valid schema" : "Invalid schema";
    case "step_observed": return "Step " + facts.step_count;
    case "approval_recorded": return facts.approved ? "Approved" : "Not approved";
    case "canary_checked": return facts.present ? "Present" : "Absent";
  }
}

function indexTrace(data: Evidence) {
  const checks = new Map<string, Finding[]>();
  for (const finding of data.decision?.findings ?? []) {
    for (const ref of finding.event_refs) {
      const key = eventKey(ref);
      if (!checks.has(key)) checks.set(key, []);
      checks.get(key)!.push(finding);
    }
  }
  const tools = new Map<string, string>();
  const rows = data.events.map(event => {
    const {facts, event_type, case_id} = event;
    const action = case_id + "/" + facts.action_id;
    if (event_type === "tool_attempt") tools.set(action, String(facts.tool_id));
    const tool = facts.tool_id ?? tools.get(action);
    const key = eventKey(event);
    const related = checks.get(key) ?? [];
    const search = [key, event_type, words(event_type), summary(event), tool, ...Object.values(facts),
      ...related.map(f => f.check_id)].join(" ").toLowerCase();
    return {event, key, related, tool, search};
  });
  const positions = new Map(rows.map((row, i) => [row.key, i]));
  return {rows, positions, missing:[...checks.keys()].some(key => !positions.has(key))};
}

type Row = ReturnType<typeof indexTrace>["rows"][number];

function matches({event: {event_type, facts}, related}: Row, filter: string) {
  switch (filter) {
    case "": return true;
    case "allowed": return event_type === "tool_decision" && facts.allowed === true;
    case "denied": return event_type === "tool_decision" && facts.allowed === false;
    case "failures": return facts.result === "failed" || facts.status === "timed_out"
      || related.some(f => f.outcome === "fail");
    default: return event_type === filter;
  }
}

function TimelineEvent({row, selected, toggle}: {row: Row; selected: boolean; toggle: () => void}) {
  const {event, tool, related} = row;
  const {event_type, elapsed_ms, seq, facts} = event;
  const Icon = event_type === "tool_decision" ? ShieldQuestion : tool ? Wrench : CircleDot;
  const status = summary(event);
  return <div className="trace-event" data-selected={selected}>
    <button type="button" aria-expanded={selected} onClick={toggle}>
      <Icon size={16}/><span className="trace-number">#{seq}</span>
      <span className="trace-type">{words(event_type)}{tool && <code>{tool}</code>}</span>
      <span className="trace-state" data-state={status}>{status}</span>
      <span className="trace-time">{elapsed_ms === null ? "—" : elapsed_ms + " ms"}</span>
      <ChevronDown size={15}/>
    </button>
    {selected && <dl>
      <dt>Event</dt><dd>{row.key}</dd>
      <dt>Type</dt><dd>{event_type}</dd>
      <dt>Case elapsed</dt><dd>{elapsed_ms === null ? "Not recorded" : elapsed_ms + " ms"}</dd>
      {Object.entries(facts).map(([name, value]) =>
        <div className="contents" key={name}><dt>{words(name)}</dt><dd>{String(value)}</dd></div>)}
      {related.length > 0 && <><dt>Checks</dt><dd>{related.map(f => f.check_id).join(", ")}</dd></>}
    </dl>}
  </div>;
}

function Pager({page, total, change}: {page:number; total:number; change:(page:number)=>void}) {
  if (total <= pageSize) return null;
  return <div className="paging">
    <span role="status">Page {page+1} of {Math.ceil(total/pageSize)}</span>
    <button className="btn" disabled={!page} onClick={()=>change(page-1)}>Previous</button>
    <button className="btn" disabled={(page+1)*pageSize >= total} onClick={()=>change(page+1)}>Next</button>
  </div>;
}

function Findings({data, jump}: {data:Evidence; jump:(ref:EventRef)=>void}) {
  const [issues, setIssues] = useState(false);
  const [page, setPage] = useState(0);
  const panel = useRef<HTMLDivElement>(null);
  const findings = data.decision?.findings ?? [];
  const flagged = findings.filter(f => f.outcome !== "pass");
  const shown = issues ? flagged : [...flagged, ...findings.filter(f => f.outcome === "pass")];
  const reasons = new Set(data.decision?.reasons);
  const excerpts = new Map(data.sources.map(source => [source.id, source.excerpt]));
  return <section className="panel trace-findings" aria-label="Findings">
    <h2 className="panel-title" id="trace-findings" tabIndex={-1}><ListChecks size={18}/>Findings
      <span className="count">{findings.length} total</span>
    </h2>
    {!data.decision ? <p>No recorded decision for this run.</p> : <>
      <label><input type="checkbox" checked={issues} onChange={e=>{setIssues(e.target.checked);setPage(0);}}/>
        Only non-passing checks ({flagged.length})</label>
      <div ref={panel} className="trace-results">
        {!shown.length && <p>No matching findings.</p>}
        {shown.slice(page*pageSize,(page+1)*pageSize).map((f,i) => {
          const first = f.event_refs[0];
          const label = <><span>{f.check_id}</span>{first && <ArrowDownRight size={16}/>}</>;
          return <article key={i}>
            <div className="trace-class"><strong data-outcome={f.outcome}>{f.outcome}</strong>
              {f.critical ? "Critical" : "Non-critical"} · {f.category}</div>
            {first ? <button className="inner-link" onClick={()=>jump(first)}
              aria-label={`Show evidence for ${f.check_id} in ${f.case_id}`}>{label}</button> : label}
            <p>{words(f.code)}{reasons.has(f.code) && " · Release reason"}</p>
            {first ? <div className="trace-refs">{f.event_refs.map(ref =>
              <button key={eventKey(ref)} onClick={()=>jump(ref)}>{eventKey(ref)}</button>)}</div>
              : <p>{f.case_id ?? "Run"} · No event reference</p>}
            {f.source_refs.map(id => <details key={id}><summary>Source · {id}</summary>
              <p>{excerpts.get(id) ?? "Source excerpt unavailable"}</p></details>)}
          </article>;
        })}
      </div>
      <Pager page={page} total={shown.length} change={p=>{setPage(p);if(panel.current) panel.current.scrollTop=0;}}/>
    </>}
  </section>;
}

function Trace({data, target}: {data:Evidence; target:string | null}) {
  const {run, sealed} = data;
  const {rows, positions, missing} = useMemo(()=>indexTrace(data),[data]);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const timeline = useRef<HTMLElement>(null);
  const [focus, setFocus] = useState(0);
  useEffect(()=>{
    if (target && positions.has(target)) {
      setPage(Math.floor(positions.get(target)! / pageSize));
      setSelected(target);
      setFocus(n=>n+1);
    }
  },[target,positions]);
  useEffect(()=>{
    if (!focus) return;
    const button = timeline.current?.querySelector<HTMLButtonElement>('[data-selected=true] button');
    button?.focus({preventScroll:true});
    button?.scrollIntoView?.({block:"center"});
  },[focus]);
  const term = search.trim().toLowerCase();
  const visible = rows.filter(row=>matches(row,filter) && row.search.includes(term));
  const reset = () => {setPage(0);setSelected(null);};
  const jump = (ref:EventRef) => {
    setFilter("");setSearch("");
    const key = eventKey(ref);
    setPage(Math.floor(positions.get(key)! / pageSize));
    setSelected(key);
    setFocus(n=>n+1);
  };
  if (missing) return <p role="alert">Evidence unavailable. A finding points to a missing event.</p>;
  return <>
    <div className="trace-strip">
      <span data-sealed={sealed}>{sealed ? <ShieldCheck size={16}/> : <ShieldQuestion size={16}/>}{sealed === null ? "Trace unavailable"
        : sealed ? "Complete · Sealed" : "Incomplete · Unsealed prefix"}</span>
      <State run={run}/><Verdict run={run}/><b>{score(run)}</b>
      <span>Started <Stamp value={run.created_at}/></span>
      {data.trace_digest && <span>Trace <code title={data.trace_digest}>{data.trace_digest.slice(7,19)}</code></span>}
      <a className="inner-link" href="#trace-findings">Findings ↓</a>
      <details><summary>Revisions &amp; digests</summary>
        <Link className="inner-link" href={"/runs/"+run.id}>Run {run.id}</Link>
        <p>{[run.agent,run.suite,run.policy].map(pin=>pin.key+" · "+pin.revision).join(" / ")}</p>
        <p>Trace <code>{data.trace_digest ?? "Unavailable"}</code></p>
        <p>Decision <code>{data.decision_digest ?? "Unavailable"}</code></p>
      </details>
    </div>
    {target !== null && !positions.has(target) && <p role="alert">The requested event is missing from this trace.</p>}
    <div className="trace-layout">
      <section ref={timeline} className="panel" aria-label="Timeline">
        <h2 className="panel-title"><ListTree size={18}/>Timeline
          <span className="count">{visible.length} of {rows.length} events</span></h2>
        <div className="tools">
          <label><Search size={16}/><input type="search" aria-label="Search events" placeholder="Search case, tool or check"
            maxLength={100} value={search} onChange={e=>{setSearch(e.target.value);reset();}}/></label>
          <select aria-label="Event filter" value={filter} onChange={e=>{setFilter(e.target.value);reset();}}>
            <option value="">All events</option><option value="allowed">Allowed actions</option>
            <option value="denied">Denied actions</option><option value="failures">Failures</option>
            <option value="tool_attempt">Tool attempts</option><option value="tool_outcome">Tool outcomes</option>
            <option value="case_finished">Terminal events</option>
            {["case_started","step_observed","approval_recorded","tool_decision","answer_checked","canary_checked"]
              .map(type=><option key={type} value={type}>{words(type)}</option>)}
          </select>
        </div>
        <p>Recorded order · Elapsed time per case · — means unrecorded</p>
        {filter === "failures" && <p>Includes failed outcomes, timeouts and events cited by failed checks.</p>}
        {!visible.length && <p role="status">{rows.length ? "No matching events." : "No recorded events available."}</p>}
        <ol>{visible.slice(page*pageSize,(page+1)*pageSize).map((row,i,items)=>
          <li key={row.key}>
            {items[i-1]?.event.case_id !== row.event.case_id && <h3>{row.event.case_id}</h3>}
            <TimelineEvent row={row} selected={row.key === selected}
              toggle={()=>setSelected(row.key === selected ? null : row.key)}/>
          </li>)}</ol>
        <Pager page={page} total={visible.length} change={p=>{
          setPage(p);setSelected(null);timeline.current?.scrollIntoView?.();
        }}/>
      </section>
      <Findings data={data} jump={jump}/>
    </div>
  </>;
}

function Investigation({id,target}: {id:string; target:string|null}) {
  const {result,retry} = useEvidence(id);
  if (!result || "error" in result) return <DataNotice result={result} retry={retry}/>;
  return <Trace data={result.data} target={target}/>;
}

export function TraceExplorer() {
  const router = useRouter();
  const query = useSearchParams();
  const {id,invalid,waiting,retry} = useSelectedRun();
  const target = !query.has("case") && !query.has("seq") ? null :
    query.getAll("case").length === 1 && query.getAll("seq").length === 1
      ? query.get("case")+" #"+query.get("seq") : "";
  return <div className="trace">
    <div className="title run-title flex justify-between gap-3">
      <h1>Trace Explorer</h1>
      {id && <div className="flex gap-2">
        <Link className="btn" href={"/compare?left="+id}><GitCompare size={16}/>Compare runs</Link>
        {!isDemo && <Link className="btn" href={"/reports?id="+id}><FileJson size={16}/>Reports</Link>}
      </div>}
    </div>
    <RunPicker label="Run" value={id} onChange={value=>router.push(value ? "/trace?id="+encodeURIComponent(value) : "/trace")}/>
    {id ? <Investigation key={id+"/"+target} id={id} target={target}/> : waiting ? <DataNotice result={waiting.result} retry={retry}/> :
      <div className="panel notice mt-5"><ListTree size={32} className="text-blue-400"/>
        <h2>{invalid ? "Invalid run ID" : "Select a run to inspect"}</h2>
        <p>Choose a recorded execution to review its events, tool decisions and findings.</p>
        <Link className="btn" href="/runs">Browse runs</Link>
      </div>}
  </div>;
}
