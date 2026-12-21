import { Suspense } from "react";
import { Reports } from "../../components/reports";
import "../reports.css";

export const metadata = { title: "Portable reports · AgentProof AI" };

export default function Page() {
  return <Suspense fallback={<p role="status">Loading reports…</p>}><Reports/></Suspense>;
}
