"use client";

import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useHistory, useResource } from "./run-data";
import { isEvidence, type Evidence } from "../lib/evidence";
import { validId } from "../lib/runs";
import { messages } from "../lib/connection";

const running = (data:Evidence) => data.run.state === "running";

export function useEvidence(id:string) {
  const resource = useResource(validId(id) ? "/api/runs/"+id+"/evidence" : "", isEvidence, running);
  if (id && !validId(id)) return {...resource,result:{error:"invalid" as const}};
  return resource;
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
