import { Suspense } from "react";
import { TraceExplorer } from "../../components/trace";
import "../trace.css";

export const metadata = { title: "Trace Explorer · AgentProof AI" };

export default function TracePage() {
  return <Suspense fallback={<p role="status">Loading trace…</p>}><TraceExplorer/></Suspense>;
}
