// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { StatusProvider } from "../components/status";
import { Overview } from "../components/workspace";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function renderOverview() {
  render(<StatusProvider><Overview/></StatusProvider>);
}

test("waits for authenticated empty data before showing the quickstart", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({status:"connected",hasRuns:false})));
  renderOverview();
  expect(screen.getByRole("status").textContent).toContain("Checking");
  await screen.findByText("No runs yet");
  fireEvent.click(screen.getByRole("button", {name:"View quickstart"}));
  expect(screen.getByRole("dialog").textContent).toContain("Python SDK");
});

test("handles network failure and retries without inventing empty history", async () => {
  const fetch = vi.fn().mockRejectedValueOnce(new Error("private message"))
    .mockResolvedValueOnce(Response.json({status:"connected",hasRuns:true}));
  vi.stubGlobal("fetch", fetch);
  renderOverview();
  expect((await screen.findByRole("alert")).textContent).toContain("could not be reached");
  expect(document.body.textContent).not.toContain("private message");
  fireEvent.click(screen.getByRole("button", {name:"Try again"}));
  await screen.findByText("Recorded runs available");
  expect(screen.queryByText("No runs yet")).toBeNull();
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
