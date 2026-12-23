"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { isStatic } from "../lib/mode";
import { readResult } from "../lib/run-client";
import { isPage } from "../lib/runs";
import { isConnection, type Connection } from "../lib/connection";

type Snapshot = Connection | { status: "loading" };
const Context = createContext<{ state: Snapshot; refresh: () => void } | null>(null);

export function useStatus() {
  const value = useContext(Context);
  if (!value) throw new Error("Missing connection context");
  return value;
}

export function StatusProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<Snapshot>({ status: "loading" });
  const current = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    current.current?.abort();
    const controller = new AbortController();
    current.current = controller;
    setState({ status: "loading" });
    const deadline = setTimeout(() => controller.abort(), 8000);
    try {
      if (isStatic) {
        const result = await readResult("/api/runs", isPage, controller.signal);
        if (controller === current.current) setState("data" in result
          ? { status: "connected", hasRuns: result.data.items.length > 0 } : { status: "error", code: result.error });
        return;
      }
      const response = await fetch("/api/connection", {
        signal: controller.signal, cache: "no-store", credentials: "omit", redirect: "error",
      });
      const body: unknown = await response.json();
      if (controller === current.current) {
        setState(isConnection(body) && response.ok === (body.status === "connected")
          ? body : { status: "error", code: "invalid_response" });
      }
    } catch {
      if (controller === current.current) setState({
        status: "error", code: controller.signal.aborted ? "timeout" : "unavailable",
      });
    } finally {
      clearTimeout(deadline);
    }
  }, []);

  useEffect(() => {
    void refresh();
    return () => { current.current?.abort(); current.current = null; };
  }, [refresh]);
  return <Context.Provider value={{ state, refresh }}>{children}</Context.Provider>;
}
