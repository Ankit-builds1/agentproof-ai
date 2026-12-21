import { Suspense } from "react";
import { TraceExplorer } from "../../components/trace";
import "../trace.css";

export default function TracePage() {
  return <Suspense fallback={<p role="status">Loading trace…</p>}><TraceExplorer/></Suspense>;
}
