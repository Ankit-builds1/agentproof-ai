import { existsSync, readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { isEvidence } from "../lib/evidence";
import { recorded } from "../lib/recorded";
import { isInspection } from "../lib/reports";
import { isPage, isRun } from "../lib/runs";

const read = (path:string):unknown => JSON.parse(readFileSync(recorded(path).replace("/data","recorded"),"utf8"));

test("each read maps to a recorded file that the dashboard accepts", () => {
  const page = read("/api/runs?totals=false");
  if (!isPage(page)) throw new Error("Invalid recorded history");
  expect(page.items).toHaveLength(2);
  for (const {id} of page.items) {
    expect(isRun(read(`/api/runs/${id}`))).toBe(true);
    expect(isEvidence(read(`/api/runs/${id}/evidence`))).toBe(true);
  }
  expect(isInspection(read("/api/sample"))).toBe(true);
});

test("other addresses never reach a recorded file", () => {
  for (const path of ["/api/runs/../../secret","/api/runs/not-an-id/evidence","/api/reports/replay"]) {
    expect(existsSync(recorded(path).replace("/data","recorded"))).toBe(false);
  }
});
