"use client";

import { Activity, ArrowRight, Check, CircleAlert, Database, KeyRound, LoaderCircle, RefreshCw, Server, SquareTerminal } from "lucide-react";
import Link from "next/link";
import { messages } from "../lib/connection";
import { useStatus } from "./status";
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

const checks = [
  { title: "API health", label: "Healthy", path: "/healthz", Icon: Activity },
  { title: "Runner status", label: "Ready", path: "/readyz", Icon: Server },
  { title: "Owner access", label: "Verified", path: "/v1/runs?limit=1", Icon: KeyRound },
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

export function Notice() {
  const { state, refresh } = useStatus();
  if (state.status === "loading") return <div role="status" className="notice">
    <LoaderCircle size={24} className="motion-safe:animate-spin text-blue-400"/>Checking the local API…
  </div>;
  if (state.status === "error") return <div role="alert" className="notice">
    <CircleAlert size={32} className="text-amber-300"/>
    <h2>Connection unavailable</h2><p>{messages[state.code]}</p>
    <div className="flex gap-3 flex-wrap justify-center">
      <button className="btn" onClick={refresh}>Try again</button>
      <Guide className="btn primary">Setup guide<ArrowRight size={16}/></Guide>
    </div>
  </div>;
  return null;
}

export function Overview() {
  const { state } = useStatus();
  return <>
    <Title title="Overview" subtitle="Check your local services and run activity."/>
    <Checks/>
    <section className="panel activity">
      <div className="panel-title"><Database size={17}/>Run activity</div>
      {state.status !== "connected" ? <Notice/> :
        <div className="empty">
          <div className="art" aria-hidden="true"/>
          <h2>{state.hasRuns ? "Recorded runs available" : "No runs yet"}</h2>
          <p>{state.hasRuns ? "Use the Python SDK to inspect your saved runs and their decisions." :
            "Submit your first fixture with the Python SDK to record a run in this workspace."}</p>
          <Guide className="btn primary"><SquareTerminal size={17}/>View quickstart</Guide>
        </div>}
    </section>
  </>;
}

export function ConnectionPanel() {
  const { state } = useStatus();
  return <>
    <Title title="Connection" subtitle="Check the dashboard’s read-only access to the local API."/>
    <Checks detailed/>
    <section className="panel activity">
      <div className="panel-title"><Server size={18}/>Local API</div>
      {state.status !== "connected" ? <Notice/> :
        <div className="details">
          <h2>All checks passed</h2>
          <p>The local API responded, the runner is ready and the API accepted the server’s owner token. Refresh to check again.</p>
          <p>This dashboard can check for existing runs. Only the server communicates with the authenticated API.</p>
          <Link className="btn" href="/">Back to overview<ArrowRight size={16}/></Link>
        </div>}
    </section>
  </>;
}
