import { Suspense } from "react";
import { Compare } from "../../components/compare";
import "../compare.css";

export const metadata = { title: "Compare runs · AgentProof AI" };

export default function Page() {
  return <Suspense fallback={<p role="status">Loading comparison…</p>}><Compare/></Suspense>;
}
