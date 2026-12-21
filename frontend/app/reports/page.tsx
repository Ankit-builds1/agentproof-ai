import { Suspense } from "react";
import { Reports } from "../../components/reports";
import "../reports.css";

export default function Page() {
  return <Suspense fallback={<p role="status">Loading reports…</p>}><Reports/></Suspense>;
}
