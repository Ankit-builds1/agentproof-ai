// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { StatusProvider } from "../components/status";
import { Overview } from "../components/workspace";

vi.mock("next/navigation", () => ({useRouter:()=>({push:vi.fn()})}));
const empty = {items:[],total:0,next_cursor:null,verdicts:{pass:0,block:0,incomplete:0,undecided:0}};
const pin = {key:"support",revision:"2"};
const stamp = "2026-12-13T01:02:03Z";
const run = {id:crypto.randomUUID(),state:"finalized",created_at:stamp,finished_at:stamp,
  agent:pin,suite:pin,policy:pin,decision_status:"pass",score_bps:10000};

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function renderOverview() {
  render(<StatusProvider><Overview/></StatusProvider>);
}

test("waits for authenticated empty data before showing the quickstart", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(Response.json({status:"connected",hasRuns:false}))
    .mockResolvedValueOnce(Response.json(empty)));
  renderOverview();
  expect(screen.getByRole("status").textContent).toContain("Checking");
  await screen.findByText("No runs yet");
  fireEvent.click(screen.getByRole("button", {name:"View quickstart"}));
  expect(screen.getByRole("dialog").textContent).toContain("Python SDK");
});

test("handles network failure and retries without inventing empty history", async () => {
  const fetch = vi.fn().mockRejectedValueOnce(new Error("private message"))
    .mockResolvedValueOnce(Response.json({status:"connected",hasRuns:true}))
    .mockResolvedValueOnce(Response.json({...empty,items:[run],total:201,verdicts:null}));
  vi.stubGlobal("fetch", fetch);
  renderOverview();
  expect((await screen.findByRole("alert")).textContent).toContain("could not be reached");
  expect(document.body.textContent).not.toContain("private message");
  fireEvent.click(screen.getByRole("button", {name:"Try again"}));
  await screen.findByText("Latest run");
  expect(screen.getByTestId("total").textContent).toBe("201");
  expect(screen.getByTestId("pass").textContent).toBe("—");
  expect(screen.queryByText("No runs yet")).toBeNull();
});

test("retries an ambiguous submission with the same request key", async () => {
  const fetch = vi.fn().mockResolvedValueOnce(Response.json({status:"connected",hasRuns:false}))
    .mockResolvedValueOnce(Response.json(empty))
    .mockResolvedValueOnce(Response.json({status:"error",code:"timeout"},{status:504}))
    .mockResolvedValueOnce(Response.json({status:"error",code:"busy"},{status:503}));
  vi.stubGlobal("fetch",fetch);
  renderOverview();
  await screen.findByText("No runs yet");
  fireEvent.click(screen.getByRole("button",{name:"New run"}));
  fireEvent.click(screen.getByRole("button",{name:"Confirm run"}));
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button",{name:"Retry submission"}));
  await screen.findByText(/Another fixture is running/);
  expect(fetch.mock.calls[2]?.[1].body).toEqual(fetch.mock.calls[3]?.[1].body);
});

test("refuses a malformed connection projection", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({status:"connected",hasRuns:null})));
  renderOverview();
  expect((await screen.findByRole("alert")).textContent).toContain("unexpected response");
});

test("distinguishes authentication failure from an empty workspace", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({status:"error",code:"unauthorized"},{status:401})));
  renderOverview();
  expect((await screen.findByRole("alert")).textContent).toContain("rejected");
  expect(screen.queryByText("No runs yet")).toBeNull();
});
