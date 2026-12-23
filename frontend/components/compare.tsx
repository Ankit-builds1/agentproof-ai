"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { ArrowUpRight, GitCompareArrows, ListFilter } from "lucide-react";
import { compare, demoPair, type Difference, type Observation } from "../lib/compare";
import { messages } from "../lib/connection";
import { isDemo } from "../lib/mode";
import type { Evidence, Finding } from "../lib/evidence";
import { explain, tally } from "../lib/findings";
import { readResult } from "../lib/run-client";
import { isPage, validId, type Run } from "../lib/runs";
import { Refs, RunPicker, useEvidence } from "./investigate";
import { DataNotice } from "./run-data";
import { score, State, Verdict } from "./run-table";

function pick(left:string,right:string) {
  const params = new URLSearchParams({left,right});
  window.history.replaceState(null,"",window.location.pathname + "?" + params);
}

function DemoPair({auto}:{auto:boolean}) {
  const [busy,setBusy] = useState(auto);
  const [notice,setNotice] = useState("");
  useEffect(() => {
    if (!busy) return;
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal,AbortSignal.timeout(15000)]);
    async function findPair() {
      const rows:Run[] = [];
      const params = new URLSearchParams({totals:"false"});
      for (let i=0;i<10;i++) {
        const result = await readResult("/api/runs?" + params,isPage,signal);
        if (controller.signal.aborted) return;
        if ("error" in result) return setNotice(messages[result.error]);
        rows.push(...result.data.items);
        const pair = demoPair(rows);
        if (pair) return pick(...pair);
        if (!result.data.next_cursor) break;
        params.set("cursor",result.data.next_cursor);
      }
      setNotice("No completed pair in the latest 50 runs. Choose two runs below or record both fixtures in Runs.");
    }
    void findPair().finally(() => { if (!controller.signal.aborted) setBusy(false); });
    return () => controller.abort();
  },[busy]);
  return <>
    <button className="btn" disabled={busy} onClick={()=>{setNotice("");setBusy(true);}}>
      <GitCompareArrows size={16}/>{busy ? "Finding runs…" : "Reference vs Faulty"}
    </button>
    {notice && <p role="status" className="w-full">{notice}</p>}
  </>;
}

function Summary({item,other,side}:{item:Evidence;other:Evidence;side:string}) {
  const {run,sealed,decision_digest} = item;
  return <section className="panel cmp-summary" aria-label={"Run " + side + " summary"}>
    <div className="flex items-center gap-3 flex-wrap">
      <b className="cmp-side">{side}</b>
      <h2>{run.agent.key} · {run.agent.revision}</h2>
      <Verdict run={run}/>
    </div>
    <Link href={"/runs/"+run.id} className="inner-link font-mono my-3">{run.id}</Link>
    <div className="cmp-score">
      <strong>{run.score_bps === null ? "No score" : score(run)}</strong>
      <State run={run}/>
      <span className={sealed ? "" : "text-amber-300"}>
        {sealed === null ? "Trace unavailable" : sealed ? "Sealed" : "Incomplete · unsealed"}
      </span>
    </div>
    <dl>
      {(["suite","policy"] as const).map(k=><div key={k}>
        <dt>{k}</dt>
        <dd>{run[k].key} · {run[k].revision}
          {(run[k].key !== other.run[k].key || run[k].revision !== other.run[k].revision)
            && <span className="text-amber-300"> · differs</span>}
        </dd>
      </div>)}
      <div><dt>Decision digest</dt><dd><code>{decision_digest ?? "Unavailable"}</code></dd></div>
    </dl>
    <div className="flex flex-wrap gap-4 mt-4">
      <Link href={"/trace?id="+run.id} className="inner-link">View trace<ArrowUpRight size={15}/></Link>
      {item.exportable && <Link href={"/reports?id="+run.id} className="inner-link">Open report<ArrowUpRight size={15}/></Link>}
    </div>
  </section>;
}

function Value({item,id,side}:{item?:Observation;id:string;side:string}) {
  return <div className="cmp-value">
    <b className="cmp-side">{side}</b>
    {!item ? <p>Not recorded</p> : "event" in item ? <div>
      <b>{item.tool && item.tool+" · "}{item.event.event_type.replaceAll("_"," ")}</b>
      {item.event.event_type === "tool_decision" && (item.event.facts.allowed
        ? <b className="text-emerald-300"> · Allowed</b>
        : <b className="text-amber-300"> · Denied</b>)}
      <p>{Object.entries(item.event.facts).filter(([key])=>key!=="tool_id")
        .map(([key,v])=>key.replaceAll("_"," ")+" = "+v).join(" · ")}</p>
      <p>{item.event.elapsed_ms === null ? "Elapsed time unavailable" : item.event.elapsed_ms+" ms"}</p>
      <Refs id={id} refs={[item.event]}/>
    </div> : <div>
      <b className={item.outcome === "pass" ? "text-emerald-300" : "text-amber-300"}>{item.outcome.toUpperCase()}</b>
      {" · "}{item.critical ? "Critical" : "Non-critical"}
      <p>{item.code.replaceAll("_"," ")}</p>
      {!!item.source_refs.length && <p>Sources · {item.source_refs.join(", ")}</p>}
      <Refs id={id} refs={item.event_refs}/>
    </div>}
  </div>;
}

function Row({row,a,b}:{row:Difference;a:Evidence;b:Evidence}) {
  const item = row.a ?? row.b!;
  const title = "event" in item ? item.event.case_id : [item.case_id,item.category,item.check_id].filter(Boolean).join(" / ");
  const call = "event" in item && item.event.event_type === "tool_attempt" && a.sealed && b.sealed;
  const label = call && !row.a ? "Added call" : call && !row.b ? "Removed call" : row.changes.join(", ");
  return <li>
    <div className="cmp-caption">{title}<span className={label ? "text-amber-300" : ""}>
      {row.a && row.b ? "Both · "+(label ? "Changed "+label : "Unchanged") : label}
    </span></div>
    <div className="cmp-columns">
      <Value item={row.a} id={a.run.id} side="A"/>
      <Value item={row.b} id={b.run.id} side="B"/>
    </div>
  </li>;
}

const modes = ["Findings","Tool activity","Trace events"] as const;
const filters = {
  "Differences":(r:Difference)=>r.changes.length > 0,
  "All":()=>true,
  "Both":(r:Difference)=>!!r.a && !!r.b,
  "A only":(r:Difference)=>!r.b,
  "B only":(r:Difference)=>!r.a,
};

const verdicts = {pass:"Passed",block:"Blocked",incomplete:"Incomplete"};
const percent = (bps:number|null) => bps === null ? "No score" : bps/100+"%";

function Outcome({a,b,rows}:{a:Evidence;b:Evidence;rows:Difference[]}) {
  const x = a.decision, y = b.decision;
  if (!x || !y) return null;
  const p = tally(x), q = tally(y);
  const changed = rows.filter(row=>{
    const from = row.a && "outcome" in row.a ? row.a.outcome : null;
    const to = row.b && "outcome" in row.b ? row.b.outcome : null;
    return from !== to;
  });
  const facts = [
    ["Release decision",verdicts[x.status],verdicts[y.status]],
    ["Score",percent(x.score_bps),percent(y.score_bps)],
    ["Checks passed",p.passed+" of "+p.total,q.passed+" of "+q.total],
    ["Checks not passing",p.failed,q.failed],
    ["Critical failures",p.critical,q.critical],
  ];
  return <section className="panel activity" aria-label="What changed">
    <h2 className="panel-title"><GitCompareArrows size={18}/>What changed
      <span className="count">{changed.length} {changed.length === 1 ? "check" : "checks"} with a different result</span></h2>
    <table className="cmp-table">
      <thead><tr><th scope="col">Measure</th><th scope="col">A · {a.run.agent.revision}</th><th scope="col">B · {b.run.agent.revision}</th></tr></thead>
      <tbody>{facts.map(([name,left,right])=><tr key={name}><th scope="row">{name}</th><td>{left}</td>
        <td className={left === right ? "" : "text-amber-300"}>{right}</td></tr>)}</tbody>
    </table>
    {changed.length > 0 && <ul className="cmp-changes">{changed.map((row,i)=>{
      const from = row.a as Finding|undefined, to = row.b as Finding|undefined;
      const item = [to,from].find(f=>f && f.outcome !== "pass") ?? to ?? from!;
      return <li key={i}>
        <div><b className="font-mono">{item.check_id}</b><p>{item.case_id ?? "Whole run"}</p></div>
        <div><b>{explain(item.code)}</b><p>A {from?.outcome ?? "not recorded"} · B {to?.outcome ?? "not recorded"}</p></div>
        <div>{([["A",a,from],["B",b,to]] as const).map(([side,run,f])=>!!f?.event_refs.length &&
          <div key={side} className="flex gap-2 items-baseline"><small>{side}</small><Refs id={run.run.id} refs={f.event_refs}/></div>)}</div>
      </li>;
    })}</ul>}
  </section>;
}

function Differences({a,b,tables}:{a:Evidence;b:Evidence;tables:ReturnType<typeof compare>}) {
  const [mode,setMode] = useState<typeof modes[number]>("Findings");
  const [filter,setFilter] = useState<keyof typeof filters>("Differences");
  const [page,setPage] = useState(0);
  const rows = tables[mode]?.filter(filters[filter]);
  const start = page*12;
  return <section className="panel activity">
    <div className="tools">
      {modes.map(m=><button key={m} className="btn" aria-pressed={mode===m}
        onClick={()=>{setMode(m);setPage(0);}}>{m}</button>)}
      <ListFilter className="ml-auto text-muted" size={16}/>
      <select aria-label="Compare rows" value={filter} onChange={e=>{setFilter(e.target.value as keyof typeof filters);setPage(0);}}>
        {Object.keys(filters).map(f=><option key={f}>{f}</option>)}
      </select>
    </div>
    {!rows ? <p role="status" className="p-5">Comparison unavailable. Both runs need {mode==="Findings" ? "decisions" : "recorded traces"}.</p> : <>
      <p className="px-5 py-3 text-[13px]">
        {mode === "Findings" ? "Checks match by case, category and check ID. Follow each link to inspect the recorded evidence."
          : "Events match by case, type, tool and occurrence. Each decision and outcome follows its own attempt. Only projected fields are shown."}
        {mode !== "Findings" && " Rows follow A, then B-only events."}
        {a.trace_digest && b.trace_digest && a.trace_digest !== b.trace_digest &&
          " The full trace digests differ."}
        {(a.sealed === false || b.sealed === false) && " Unsealed traces show only recorded prefixes. Missing events may follow the cutoff."}
      </p>
      {!rows.length ? <p role="status" className="p-5">No rows match this filter.</p> :
        <ul>{rows.slice(start,start+12).map((row,i)=><Row key={mode+filter+(start+i)} row={row} a={a} b={b}/>)}</ul>}
      <div className="paging"><span role="status">{rows.length ? (start+1)+"–"+Math.min(rows.length,start+12)+" of " : ""}{rows.length} rows</span>
        {rows.length>12 && <>
          <button className="btn" disabled={!page} onClick={()=>setPage(page-1)}>Previous</button>
          <button className="btn" disabled={start+12>=rows.length} onClick={()=>setPage(page+1)}>Next</button>
        </>}
      </div>
    </>}
  </section>;
}

function Comparison({a,b}:{a:Evidence;b:Evidence}) {
  const tables = useMemo(()=>compare(a,b),[a,b]);
  return <>
    <Outcome a={a} b={b} rows={tables.Findings ?? []}/>
    <Differences key={a.run.state+b.run.state} a={a} b={b} tables={tables}/>
  </>;
}

function Pair({left,right}:{left:string;right:string}) {
  const a = useEvidence(left), b = useEvidence(right);
  if (!a.result || "error" in a.result) return <DataNotice result={a.result} retry={a.retry}/>;
  if (!b.result || "error" in b.result) return <DataNotice result={b.result} retry={b.retry}/>;
  const x = a.result.data, y = b.result.data;
  if (x.run.id!==left || y.run.id!==right) return <p role="alert">The selected runs could not be verified.</p>;
  return <>
    <div className="cmp-columns">
      <Summary item={x} other={y} side="A"/>
      <Summary item={y} other={x} side="B"/>
    </div>
    <Comparison a={x} b={y}/>
  </>;
}

export function Compare() {
  const query = useSearchParams();
  const id = (key:string) => {
    const value = query.get(key);
    return validId(value) && query.getAll(key).length===1 ? value.toLowerCase() : "";
  };
  const left=id("left"), right=id("right");
  return <div className="cmp">
    <div className="title flex flex-wrap justify-between gap-3">
      <div><h1>Compare runs</h1><p>{isDemo ? "Compare the Reference and Faulty fixtures." : "Choose two executions or find a fixture pair in the latest 50 runs."}</p></div>
      <DemoPair key={left+":"+right} auto={isDemo && !(left && right)}/>
    </div>
    <div className="cmp-columns mb-4">
      <RunPicker label="Run A" value={left} exclude={right} onChange={v=>pick(v,right)}/>
      <RunPicker label="Run B" value={right} exclude={left} onChange={v=>pick(left,v)}/>
    </div>
    {left && right && left!==right ? <Pair key={left+right} left={left} right={right}/> :
      <div className="panel notice"><GitCompareArrows size={32} className="text-blue-400"/>
        <h2>{left && left===right ? "Choose different runs" : "Select a pair to compare"}</h2>
        <p>Review scores, findings and tool behavior side by side.{!isDemo && " You can record new fixtures in Runs."}</p>
        <Link className="inner-link" href="/runs">Browse runs<ArrowUpRight size={15}/></Link>
      </div>}
  </div>;
}
