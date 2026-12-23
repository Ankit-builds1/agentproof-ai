"use client";

import { Activity, ArrowRight, Check, CircleAlert, KeyRound, LoaderCircle, RefreshCw, Server } from "lucide-react";
import Link from "next/link";
import { messages } from "../lib/connection";
import { isDemo, isStatic } from "../lib/mode";
import { useStatus } from "./status";
import { RunOverview } from "./run-overview";
import { Guide } from "./guide";

function Title({ title, subtitle }: { title: string; subtitle: string }) {
  const { state, refresh } = useStatus();
  const loading = state.status === "loading";
  return <div className="title flex justify-between gap-2">
    <div><h1>{title}</h1><p>{subtitle}</p></div>
    <button className="btn" aria-label="Refresh status" disabled={loading} onClick={refresh}>
      <RefreshCw size={16} className={loading ? "motion-safe:animate-spin" : ""}/><span className="desktop">Refresh</span>
    </button>
  </div>;
}

// Only the first row is a live check. The second describes how the site is built.
const siteFacts = [
  { title: "Run history", label: "Recorded data loaded" },
  { title: "Site type", label: "Static files, no API" },
];

const checks = [
  { title: "API health", label: "Healthy", path: "/healthz", Icon: Activity },
  { title: isDemo ? "Demo snapshot" : "Runner status", label: "Ready", path: "/readyz", Icon: Server },
  { title: isDemo ? "Sample access" : "Owner access", label: "Verified", path: "/v1/runs?limit=1", Icon: KeyRound },
];

function Checks({ detailed = false }) {
  const { state } = useStatus();
  return <section className="checks grid grid-cols-1 sm:grid-cols-3" aria-label="Service checks">
    {checks.map(({title,label,path,Icon}) => <div className="panel check flex items-center gap-4" key={title}>
      <div className="tile"><Icon size={22}/></div>
      <div><div className="text-muted text-[13px] font-medium">{title}</div>
        <div className="check-value">{state.status === "connected" ? label : state.status === "loading" ? "Checking" : "Unverified"}</div>
        {detailed && <code>{path}</code>}
      </div>
      {state.status === "connected" && <span className="tick ml-auto"><Check size={13} strokeWidth={3}/></span>}
    </div>)}
  </section>;
}

export function Health() {
  const { state } = useStatus();
  if (isStatic) return <dl className="facts">{siteFacts.map(({title,label}, i) => {
    const known = i > 0 || state.status === "connected";
    return <div key={title}><dt>{title}</dt><dd data-good={known}>{known ? label :
      state.status === "loading" ? "Checking" : "Not loaded"}</dd></div>;
  })}</dl>;
  return <dl className="facts">{checks.map(({title,label}) => <div key={title}><dt>{title}</dt>
    <dd data-good={state.status === "connected"}>{state.status === "connected" ? label : state.status === "loading" ? "Checking" : "Unverified"}</dd>
  </div>)}</dl>;
}

export function Notice() {
  const { state, refresh } = useStatus();
  if (state.status === "loading") return <div role="status" className="notice">
    <LoaderCircle size={24} className="motion-safe:animate-spin text-blue-400"/>{isDemo ? "Checking the demo…" : "Checking the local API…"}
  </div>;
  if (state.status === "error") return <div role="alert" className="notice">
    <CircleAlert size={32} className="text-amber-300"/>
    <h2>{isStatic ? "Recorded data unavailable" : "Connection unavailable"}</h2><p>{messages[state.code]}</p>
    <div className="flex gap-3 flex-wrap justify-center">
      <button className="btn" onClick={refresh}>Try again</button>
      <Guide className="btn primary">Setup guide<ArrowRight size={16}/></Guide>
    </div>
  </div>;
  return null;
}

export function Overview() {
  return <RunOverview/>;
}

export function ConnectionPanel() {
  const { state } = useStatus();
  if (isStatic) return <>
    <Title title="Site status" subtitle="Check that your browser can read the recorded runs."/>
    <section className="panel">
      <h2 className="panel-title"><Server size={18}/>Recorded data</h2>
      {state.status === "connected" ? <><Health/>
        <div className="details pt-0"><p>This site is a set of fixed files. It has no server program, database or API, so nothing here can run an agent or change a record.</p>
          <Link className="btn" href="/">Back to overview<ArrowRight size={16}/></Link></div></> : <Notice/>}
    </section>
  </>;
  return <>
    <Title title="Connection" subtitle={isDemo ? "Check access to the read-only snapshot." : "Check the dashboard’s access to the local API."}/>
    <Checks detailed/>
    <section className="panel activity">
      <div className="panel-title"><Server size={18}/>{isDemo ? "Demo API" : "Local API"}</div>
      {state.status !== "connected" ? <Notice/> :
        <div className="details">
          <h2>All checks passed</h2>
          {isDemo ? <p>The demo API responded and the dashboard can read the synthetic runs.</p> : <>
            <p>The local API responded, the runner is ready and the API accepted the server’s owner token. Refresh to check again.</p>
            <p>You can inspect runs and submit packaged fixtures. Only the server communicates with the authenticated API.</p>
          </>}
          <Link className="btn" href="/">Back to overview<ArrowRight size={16}/></Link>
        </div>}
    </section>
  </>;
}
