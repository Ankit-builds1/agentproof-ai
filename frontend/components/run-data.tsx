"use client";

import { useEffect, useState } from "react";
import { LoaderCircle, RefreshCw } from "lucide-react";
import { readResult, type Result } from "../lib/run-client";
import { isPage, isRun, type Page, type Run } from "../lib/runs";
import { messages } from "../lib/connection";
import { useStatus } from "./status";
import { NewRun } from "./new-run";
import { isDemo } from "../lib/mode";

export function useResource<T>(path: string, validate: (item:unknown) => item is T, active: (data:T)=>boolean) {
  const [resource,setResource] = useState<{path:string;result:Result<T>}>();
  const [revision,retry] = useState(0);
  useEffect(() => {
    if (!path) return;
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    const controller = new AbortController();
    const until = Date.now() + 75000;
    async function load() {
      // Background tabs can resume a scheduled poll long after the deadline.
      if (!live || Date.now() >= until) return;
      const signal = AbortSignal.any([controller.signal,AbortSignal.timeout(12000)]);
      const result = await readResult(path,validate,signal);
      if (!live) return;
      setResource({path,result});
      if ("data" in result && active(result.data) && Date.now() < until) {
        timer = setTimeout(load,1200);
      }
    }
    void load();
    return () => { live = false; clearTimeout(timer); controller.abort(); };
  },[path,validate,active,revision]);
  return {result:resource?.path === path ? resource.result : undefined, retry:() => {
    setResource(undefined); retry(value => value + 1);
  }};
}

const running = (run:Run) => run.state === "running";
const anyRunning = (page:Page) => page.items.some(running);
export function useHistory(cursor?:string, explorer=false) {
  const params = new URLSearchParams();
  if (cursor) params.set("cursor",cursor);
  if (explorer) params.set("totals","false");
  return useResource("/api/runs" + (params.size ? "?" + params : ""),isPage,anyRunning);
}
export function useRun(id:string) {
  return useResource("/api/runs/" + encodeURIComponent(id),isRun,running);
}

export function DataNotice({result,retry}:{result?:{error:keyof typeof messages};retry:()=>void}) {
  if (!result) return <div className="notice" role="status">
    <LoaderCircle className="motion-safe:animate-spin text-blue-400"/>Loading runs…
  </div>;
  return <div className="notice" role="alert"><h2>Run data unavailable</h2>
    <p>{messages[result.error]}</p><button className="btn" onClick={retry}>Try again</button></div>;
}

export function RunTitle({title,subtitle}:{title:string;subtitle:string}) {
  const {state,refresh} = useStatus();
  return <div className="title run-title flex justify-between gap-3">
    <div><h1>{title}</h1><p>{subtitle}</p></div>
    <div className="flex gap-2 items-center">
      <button className="btn refresh" aria-label="Refresh status" title="Refresh status" onClick={refresh}
        disabled={state.status === "loading"}><RefreshCw size={16}/></button>
      {!isDemo && <NewRun disabled={state.status !== "connected"}/>}
    </div>
  </div>;
}
