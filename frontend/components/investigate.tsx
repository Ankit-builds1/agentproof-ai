"use client";

import { useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowUpRight, ChevronLeft, ChevronRight } from "lucide-react";
import { useHistory, useResource } from "./run-data";
import { isEvidence, type Evidence, type EventRef } from "../lib/evidence";
import { isDemo } from "../lib/mode";
import { isPage, validId } from "../lib/runs";
import { messages } from "../lib/connection";

const running = (data:Evidence) => data.run.state === "running";

export function useEvidence(id:string) {
  const resource = useResource(validId(id) ? "/api/runs/"+id+"/evidence" : "", isEvidence, running);
  if (id && !validId(id)) return {...resource,result:{error:"invalid" as const}};
  return resource;
}

const never = () => false;

// The demo opens on its blocked run. The local workspace waits for a choice.
export function useSelectedRun() {
  const query = useSearchParams();
  const raw = query.get("id");
  const pick = raw === null && isDemo;
  const {result,retry} = useResource(pick ? "/api/runs?totals=false" : "",isPage,never);
  const items = result && "data" in result ? result.data.items : [];
  const chosen = validId(raw) && query.getAll("id").length === 1 ? raw : "";
  const id = pick ? (items.find(run=>run.decision_status === "block") ?? items[0])?.id ?? "" : chosen;
  const failed = result && "error" in result ? result : undefined;
  return {id, invalid:raw !== null && !id, waiting:pick && (!result || failed) ? {result:failed} : null, retry};
}

export function Refs({id,refs}:{id:string;refs:EventRef[]}) {
  const [limit,setLimit] = useState(6);
  return <div className="flex flex-wrap gap-2 mt-1">
    {refs.slice(0,limit).map((ref,i)=><Link key={i} className="inner-link" prefetch={false}
      href={"/trace?id="+id+"&case="+ref.case_id+"&seq="+ref.seq}>
      {ref.case_id} #{ref.seq}<ArrowUpRight size={13}/>
    </Link>)}
    {refs.length > limit && <button className="inner-link" onClick={()=>setLimit(limit+12)}>More events</button>}
  </div>;
}

type Props = {label:string;value:string;onChange:(id:string)=>void;exclude?:string};
export function RunPicker({label,value,onChange,exclude}:Props) {
  const [pages,setPages] = useState<string[]>([]);
  const {result,retry} = useHistory(pages.at(-1),true);
  const page = result && "data" in result ? result.data : null;
  const next = page?.next_cursor;
  return <div className="run-picker">
    <label>{label}
      <select aria-label={label} value={value} onChange={event=>onChange(event.target.value)}>
        <option value="">{!result ? "Loading runs…" : page?.total === 0 ? "No recorded runs" : "Select a run"}</option>
        {value && !page?.items.some(row=>row.id === value) && <option value={value}>{value}</option>}
        {page?.items.map(row=><option key={row.id} value={row.id} disabled={row.id===exclude}>
          {row.agent.revision} · {row.id.slice(0,8)} · {row.decision_status ?? row.state}
        </option>)}
      </select>
    </label>
    {(pages.length > 0 || next) && <>
      <button className="btn" aria-label={"Newer runs for "+label} disabled={!pages.length}
        onClick={()=>setPages(pages.slice(0,-1))}><ChevronLeft size={16}/></button>
      <button className="btn" aria-label={"Older runs for "+label} disabled={!next}
        onClick={()=>next && setPages([...pages,next])}><ChevronRight size={16}/></button>
    </>}
    {result && "error" in result && <p role="alert">{messages[result.error]} <button className="inner-link" onClick={retry}>Retry</button></p>}
  </div>;
}
