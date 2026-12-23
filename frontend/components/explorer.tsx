"use client";

import { ArrowLeft, ArrowRight, Search } from "lucide-react";
import { useState } from "react";
import { DataNotice, RunTitle, useHistory } from "./run-data";
import { RunTable, states } from "./run-table";
import { useStatus } from "./status";
import { isDemo } from "../lib/mode";
import { Notice } from "./workspace";

function Results() {
  const [cursors,setCursors] = useState<string[]>([]);
  const [search,setSearch] = useState("");
  const [state,setState] = useState("");
  const [verdict,setVerdict] = useState("");
  const [order,setOrder] = useState("newest");
  const {result,retry} = useHistory(cursors.at(-1),true);
  if (!result || "error" in result) return <DataNotice result={result} retry={retry}/>;
  const {items,total,next_cursor} = result.data;
  if (!total) return <div className="panel notice"><h2>No runs yet</h2><p>Select New run to record a fixture.</p></div>;
  const query = search.toLowerCase().trim();
  const rows = items.filter(row =>
    (!state || row.state === state) && (!verdict || (row.decision_status ?? "none") === verdict)
    && [row.id,row.agent.key,row.agent.revision,row.suite.key,row.suite.revision,row.policy.key,row.policy.revision]
      .some(field => field.toLowerCase().includes(query)));
  if (order === "oldest") rows.reverse();

  return <section className="panel activity">
    <div className="panel-title">Execution history <span className="count">{total} total</span></div>
    <div className="tools">
      <label><Search size={17}/>
        <input type="search" aria-label="Search this page" placeholder="Search ID, agent or revision" value={search}
          onChange={e=>setSearch(e.target.value)} maxLength={100}/>
      </label>
      <select aria-label="Status" value={state} onChange={e=>setState(e.target.value)}>
        <option value="">All statuses</option>
        {Object.entries(states).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select>
      <select aria-label="Verdict" value={verdict} onChange={e=>setVerdict(e.target.value)}>
        <option value="">All verdicts</option><option value="pass">Passed</option><option value="block">Blocked</option>
        <option value="incomplete">Incomplete</option><option value="none">No decision</option>
      </select>
      <select aria-label="Sort this page" value={order} onChange={e=>setOrder(e.target.value)}>
        <option value="newest">Newest first</option><option value="oldest">Oldest first</option>
      </select>
    </div>
    {rows.length ? <RunTable rows={rows}/> :
      <div className="notice"><h2>No matches on this page</h2>
        <button className="btn" onClick={()=>{setSearch("");setVerdict("");setState("");}}>Clear filters</button>
      </div>}
    <div className="paging">
      <span role="status">Page {cursors.length+1} · {rows.length} of {items.length} shown</span>
      <button className="btn" disabled={!cursors.length} onClick={()=>setCursors(cursors.slice(0,-1))}><ArrowLeft size={14}/>Previous</button>
      <button className="btn" disabled={!next_cursor} onClick={()=>next_cursor && setCursors([...cursors,next_cursor])}>Next<ArrowRight size={14}/></button>
    </div>
  </section>;
}

export function Explorer() {
  const {state} = useStatus();
  return <>
    <RunTitle title={isDemo ? "Run history" : "Runs explorer"} subtitle="Search, filters and sorting apply to the current page only."/>
    {state.status === "connected" ? <Results/> : <Notice/>}
  </>;
}
