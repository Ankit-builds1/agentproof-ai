// @vitest-environment jsdom
import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { useRun } from "../components/run-data";

const id=crypto.randomUUID();
const pin={key:"support",revision:"2"};
const time=new Date().toISOString();
const running={id,agent:pin,suite:pin,policy:pin,state:"running",created_at:time,finished_at:null,
  score_bps:null,decision_status:null};

afterEach(()=>{cleanup();vi.useRealTimers();vi.unstubAllGlobals();});

test("a suspended tab stops polling at the deadline and an explicit retry resumes",async()=>{
  vi.useFakeTimers();
  const read=vi.fn(async()=>Response.json(running));
  vi.stubGlobal("fetch",read);
  const {result,unmount}=renderHook(()=>useRun(id));
  await act(()=>vi.advanceTimersByTimeAsync(0));
  expect(read).toHaveBeenCalledTimes(1);
  vi.setSystemTime(Date.now()+80000);
  await act(()=>vi.advanceTimersByTimeAsync(1200));
  expect(read).toHaveBeenCalledTimes(1);
  await act(async()=>result.current.retry());
  expect(read).toHaveBeenCalledTimes(2);
  unmount();
  await vi.advanceTimersByTimeAsync(5000);
  expect(read).toHaveBeenCalledTimes(2);
});

test.each(["abandoned","execution_error","missing"])("stops automatic reads on %s",async state=>{
  vi.useFakeTimers();
  const read=vi.fn().mockResolvedValueOnce(Response.json(running)).mockResolvedValueOnce(
    state==="missing" ? Response.json({status:"error",code:"missing"},{status:404}) :
      Response.json({...running,state,finished_at:time}));
  vi.stubGlobal("fetch",read);
  const {result}=renderHook(()=>useRun(id));
  await act(()=>vi.advanceTimersByTimeAsync(80000));
  expect(read).toHaveBeenCalledTimes(2);
  expect(result.current.result).toMatchObject(state==="missing" ? {error:state} : {data:{state,decision_status:null}});
});
