import { Suspense } from "react";
import { Findings } from "../../components/findings";
import "../findings.css";

export const metadata = { title: "Findings and evidence · AgentProof AI" };

export default function Page() {
  return <Suspense fallback={<p role="status">Loading findings…</p>}><Findings/></Suspense>;
}
