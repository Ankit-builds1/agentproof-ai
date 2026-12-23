"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowUpRight, GitCompare, ListChecks, ListTree, Scale } from "lucide-react";
import type { Decision, Evidence, Finding } from "../lib/evidence";
import { effect, explain, tally, verdictReason } from "../lib/findings";
import { Refs, RunPicker, useEvidence, useSelectedRun } from "./investigate";
import { DataNotice } from "./run-data";
import { score, Stamp, Verdict } from "./run-table";

const pageSize = 10;

function Reason({data,decision}:{data:Evidence;decision:Decision}) {
  const {run} = data;
  const {total,passed,failed,critical} = tally(decision);
  return <section className="panel fd-reason" aria-label="Release decision">
    <div className="flex items-center gap-3 flex-wrap">
      <Scale size={18} className="text-blue-300"/>
      <h2>{decision.status === "pass" ? "Why this release passed" : decision.status === "block"
        ? "Why this release was blocked" : "Why there is no decision"}</h2>
      <Verdict run={run}/>
    </div>
    <p>{verdictReason(decision)}</p>
    <dl>
      <div><dt>Score</dt><dd>{score(run)}</dd></div>
      <div><dt>Checks passed</dt><dd>{passed} of {total}</dd></div>
      <div><dt>Not passing</dt><dd>{failed}</dd></div>
      <div><dt>Critical failures</dt><dd>{critical}</dd></div>
    </dl>
    <p>Execution <Link className="inner-link" href={"/runs/"+run.id}>{run.agent.key} · {run.agent.revision}</Link>
      {" "}against {run.suite.key} v{run.suite.revision} and {run.policy.key} v{run.policy.revision}, <Stamp value={run.created_at}/>.</p>
  </section>;
}

function Row({item,data,decision}:{item:Finding;data:Evidence;decision:Decision}) {
  return <li className="fd-row">
    <div>
      <strong className="fd-state" data-outcome={item.outcome}>{item.outcome}</strong>
      <h3>{item.check_id}</h3>
      <p>{item.case_id ? "Case "+item.case_id : "Whole run"}</p>
      <p>{item.critical ? "Critical" : "Non-critical"} · {item.category}</p>
    </div>
    <div>
      <b>{explain(item.code)}</b>
      <p>{effect(item,decision)}</p>
      <p>Result code <code>{item.code}</code></p>
      {item.source_refs.map(id=><p key={id}>Source {id}: {data.sources.find(s=>s.id === id)?.excerpt ?? "excerpt unavailable"}</p>)}
    </div>
    <div>
      <small>Evidence in the trace</small>
      {item.event_refs.length ? <Refs id={data.run.id} refs={item.event_refs}/> : <p>No event reference</p>}
    </div>
  </li>;
}

function Review({data}:{data:Evidence}) {
  const {decision} = data;
  const [filter,setFilter] = useState(decision && tally(decision).failed ? "open" : "all");
  const [category,setCategory] = useState("");
  const [page,setPage] = useState(0);
  if (!decision) return <div className="panel notice"><h2>No recorded decision</h2>
    <p>This execution has no findings to review.</p></div>;
  const {findings} = decision;
  const {total,passed,failed} = tally(decision);
  const rows = findings.filter(f=>(filter === "all" || (f.outcome === "pass") === (filter === "pass"))
    && (!category || f.category === category));
  const start = page*pageSize;
  const show = (value:string) => {setFilter(value);setPage(0);};
  return <>
    <Reason data={data} decision={decision}/>
    <section className="panel activity" aria-label="Findings">
      <h2 className="panel-title"><ListChecks size={18}/>Findings<span className="count">{total} recorded</span></h2>
      <div className="tools">
        {([["open","Not passing",failed],["pass","Passed",passed],["all","All",total]] as const).map(([key,label,n])=>
          <button key={key} className="btn" aria-pressed={filter === key} onClick={()=>show(key)}>{label} ({n})</button>)}
        <select aria-label="Finding category" className="ml-auto" value={category}
          onChange={e=>{setCategory(e.target.value);setPage(0);}}>
          <option value="">All categories</option>
          {[...new Set(findings.map(f=>f.category))].map(c=><option key={c} value={c}>{c[0]!.toUpperCase()+c.slice(1)}</option>)}
        </select>
      </div>
      {!rows.length && <p role="status" className="p-5">{filter === "open" && !failed ? "Every check passed." : "No matching findings."}</p>}
      <ul>{rows.slice(start,start+pageSize).map((item,i)=><Row key={start+i} item={item} data={data} decision={decision}/>)}</ul>
      {rows.length > pageSize && <div className="paging">
        <span role="status">{start+1}–{Math.min(rows.length,start+pageSize)} of {rows.length}</span>
        <button className="btn" disabled={!page} onClick={()=>setPage(page-1)}>Previous</button>
        <button className="btn" disabled={start+pageSize >= rows.length} onClick={()=>setPage(page+1)}>Next</button>
      </div>}
    </section>
  </>;
}

function Investigation({id}:{id:string}) {
  const {result,retry} = useEvidence(id);
  if (!result || "error" in result) return <DataNotice result={result} retry={retry}/>;
  return <Review data={result.data}/>;
}

export function Findings() {
  const router = useRouter();
  const {id,invalid,waiting,retry} = useSelectedRun();
  return <div className="fd">
    <div className="title run-title flex justify-between gap-3">
      <div><h1>Findings and evidence</h1><p>Each check, its result and the recorded events behind it.</p></div>
      {id && <div className="flex gap-2">
        <Link className="btn" href={"/trace?id="+id}><ListTree size={16}/>Trace</Link>
        <Link className="btn" href={"/compare?left="+id}><GitCompare size={16}/>Compare</Link>
      </div>}
    </div>
    <RunPicker label="Run" value={id} onChange={value=>router.push(value ? "/findings?id="+encodeURIComponent(value) : "/findings")}/>
    <div className="mt-5">{id ? <Investigation key={id} id={id}/> : waiting ? <DataNotice result={waiting.result} retry={retry}/> :
      <div className="panel notice"><ListChecks size={32} className="text-blue-400"/>
        <h2>{invalid ? "Invalid run ID" : "Select a run to review"}</h2>
        <p>Choose a recorded execution to see its findings.</p>
        <Link className="inner-link" href="/runs">Browse runs<ArrowUpRight size={15}/></Link>
      </div>}</div>
  </div>;
}
