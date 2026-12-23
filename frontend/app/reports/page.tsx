import { Suspense } from "react";
import { Reports } from "../../components/reports";
import { isDemo } from "../../lib/mode";
import "../reports.css";

export const metadata = { title: (isDemo ? "Reports and replay" : "Portable reports") + " · AgentProof AI" };

export default function Page() {
  return <Suspense fallback={<p role="status">Loading reports…</p>}><Reports/></Suspense>;
}
