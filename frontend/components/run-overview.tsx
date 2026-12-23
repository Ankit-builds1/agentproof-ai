"use client";

import Link from "next/link";
import { Activity, ArrowRight, Ban, CheckCircle2, CircleDashed, ClipboardCheck, GitCompare, HeartPulse, Layers, ShieldCheck, SquareTerminal } from "lucide-react";
import type { Page, Run } from "../lib/runs";
import { Guide } from "./guide";
import { isInspection } from "../lib/reports";
import { DataNotice, RunTitle, useHistory, useResource } from "./run-data";
import { RunTable, score, Stamp, Verdict } from "./run-table";
import { useStatus } from "./status";
import { Health, Notice } from "./workspace";
import { isDemo } from "../lib/mode";

const metrics = [
  { key:"total", name:"Total executions", Icon:Layers },
  { key:"pass", name:"Passed", Icon:CheckCircle2 },
  { key:"block", name:"Blocked", Icon:Ban },
  { key:"incomplete", name:"Incomplete", Icon:CircleDashed },
] as const;

function Summary({page}:{page:Page}) {
  const {total,verdicts} = page;
  const share = (n:number) => total === 0 ? 0 : 100 * n / total;
  return <section aria-label="Execution totals" className="metrics">
    {metrics.map(({key,name,Icon}) => {
      const n = key === "total" ? total : verdicts?.[key];
      return <div className={"metric panel " + key} key={key}>
        <div className="flex gap-2 items-center"><Icon size={18}/>{name}</div>
        <div className="flex justify-between items-end">
          <strong data-testid={key}>{n ?? "—"}</strong>
          {key === "total" ? <small>All runs</small> :
            n !== undefined && total > 0 && <small>{Number(share(n).toFixed(1))}%</small>}
        </div>
      </div>;
    })}
    {verdicts && total > 0 && <div className="distribution" aria-label="Verdict distribution">
      {Object.entries(verdicts).map(([key,n]) => n > 0 &&
        <span className={key} key={key} title={key+" · "+n} style={{width:share(n)+"%"}}/>)}
    </div>}
    {verdicts && verdicts.undecided > 0 && <p className="col-span-full">{verdicts.undecided} without a decision</p>}
    {!verdicts && <p className="col-span-full">Global verdict counts are unavailable above 200 runs. Each page still shows verified decisions.</p>}
  </section>;
}

function Latest({run}:{run:Run}) {
  return <Link className="panel latest" href={"/runs/"+run.id}>
    <span className="latest-label"><Activity size={18}/>Latest run</span>
    <span>{run.agent.key} <b>{run.agent.revision}</b></span>
    <span className="font-mono text-muted">{run.id.slice(0,8)}</span>
    <Stamp value={run.created_at}/>
    <Verdict run={run}/><strong>{score(run)}</strong><ArrowRight size={16}/>
  </Link>;
}

function ActivityFeed() {
  const {result,retry} = useHistory();
  if (!result || "error" in result) return <DataNotice result={result} retry={retry}/>;
  const page = result.data;
  return <>
    <Summary page={page}/>
    {page.items[0] && <Latest run={page.items[0]}/>}
    <section className="panel activity">
      <div className="panel-title">Recent executions
        <Link className="inner-link ml-auto" href="/runs">View all runs<ArrowRight size={15}/></Link>
      </div>
      {page.total ? <RunTable rows={page.items}/> :
        <div className="empty">
          <div className="art" aria-hidden="true"/>
          <h2>No runs yet</h2>
          <p>Choose New run to record your first synthetic fixture in this workspace.</p>
          <Guide className="btn"><SquareTerminal size={17}/>View quickstart</Guide>
        </div>}
    </section>
  </>;
}

function About() {
  return <section className="panel about" aria-label="About AgentProof AI">
    <p>AgentProof AI decides whether a version of an AI agent may be released. It runs the agent through a fixed test suite,
      records each step and applies a written policy. Each failed check links to the recorded events behind it.</p>
    <p>This demo holds two recorded runs of a synthetic support agent. Reference passes. Faulty is blocked.</p>
    <div className="flex flex-wrap gap-3">
      <Link className="btn primary" href="/findings"><ClipboardCheck size={16}/>See why Faulty was blocked</Link>
      <Link className="btn" href="/compare"><GitCompare size={16}/>Compare the two runs</Link>
    </div>
  </section>;
}

const fixed = () => false;
function Verification() {
  const {result,retry} = useResource("/api/sample",isInspection,fixed);
  if (!result) return <p role="status">Checking the sample report…</p>;
  if ("error" in result) return <p role="alert">Verification record unavailable. <button className="inner-link" onClick={retry}>Try again</button></p>;
  const {sealed,event_count,decision_digest} = result.data;
  return <dl className="facts">
    <div><dt>Faulty report</dt><dd data-good="true">Integrity verified</dd></div>
    <div><dt>Recorded trace</dt><dd data-good={sealed}>{event_count} events · {sealed ? "Sealed" : "Unsealed"}</dd></div>
    <div><dt>Decision digest</dt><dd><code title={decision_digest}>{decision_digest.slice(0,19)}…</code></dd></div>
  </dl>;
}

function Assurance() {
  return <div className="assurance">
    <section className="panel" aria-label="Verification status">
      <h2 className="panel-title"><ShieldCheck size={18}/>Verification status
        <Link className="inner-link ml-auto" href="/reports">Open report<ArrowRight size={15}/></Link></h2>
      <Verification/>
    </section>
    <section className="panel" aria-label="Platform health">
      <h2 className="panel-title"><HeartPulse size={18}/>Platform health
        <Link className="inner-link ml-auto" href="/connection">Details<ArrowRight size={15}/></Link></h2>
      <Health/>
    </section>
  </div>;
}

export function RunOverview() {
  const {state} = useStatus();
  return <>
    <RunTitle title="Overview" subtitle={isDemo ? "Recorded fixture results" :
      state.status === "connected" ? "Local API connected · Runner ready" : "Local execution history"}/>
    {isDemo && <About/>}
    {state.status === "connected" ? <ActivityFeed/> : <Notice/>}
    {isDemo && <Assurance/>}
  </>;
}
