import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Decision, Finding } from "../lib/evidence";
import { effect, explain, tally, verdictReason } from "../lib/findings";
import { delivered } from "../lib/licences";

const digest = "sha256:"+"a".repeat(64);
const finding = (outcome:Finding["outcome"],critical=true,code="rule_satisfied"):Finding =>
  ({case_id:"case",check_id:"check",code,critical,category:"policy",outcome,event_refs:[],source_refs:[]});
const decision = (status:Decision["status"],findings:Finding[],reasons:string[]=[]):Decision =>
  ({status,score_bps:status === "incomplete" ? null : 5000,reasons,manifest_digest:digest,trace_digest:digest,findings});

describe("finding explanations", () => {
  it("counts recorded results without changing them", () => {
    expect(tally(decision("block",[finding("pass"),finding("fail"),finding("missing",false)])))
      .toEqual({total:3,passed:1,failed:2,critical:1});
  });

  it("states the recorded reason for each verdict", () => {
    expect(verdictReason(decision("pass",[finding("pass"),finding("pass")]))).toBe("All 2 checks passed.");
    expect(verdictReason(decision("pass",[finding("fail",false)]))).toContain("Every critical check passed");
    const blocked = decision("block",[finding("fail")]);
    expect(verdictReason(blocked)).toBe("1 critical check failed. One is enough to block a release.");
    expect(verdictReason({...blocked,reasons:["below_threshold"]})).toContain("also below");
    expect(verdictReason(decision("block",[finding("fail",false)],["below_threshold"]))).toMatch(/^The score is below/);
    expect(verdictReason(decision("incomplete",[finding("missing")]))).toContain("no release decision");
  });

  it("never says that an advisory or missing result blocks a release alone", () => {
    const blocked = decision("block",[]);
    expect(effect(finding("fail"),blocked)).toContain("block the release alone");
    expect(effect(finding("fail",false),blocked)).toContain("cannot block");
    expect(effect(finding("unknown"),decision("incomplete",[]))).toContain("incomplete");
    expect(effect(finding("fail"),decision("incomplete",[]))).not.toContain("block");
    expect(effect(finding("pass"),blocked)).toBe("Supports the release.");
  });

  it("explains only codes that the evaluator can emit and names any other code", () => {
    const engine = ["evaluation","policy"].map(name=>readFileSync(`../src/agentproof/domain/${name}.py`,"utf8")).join();
    const source = readFileSync("lib/findings.ts","utf8");
    const codes = [...source.matchAll(/^ {2}([a-z_]+):"/gm)].map(match=>match[1]!);
    expect(codes.length).toBeGreaterThan(10);
    for (const code of codes) expect(engine).toContain(`"${code}"`);
    expect(explain("new_code")).toBe("Recorded result: new code.");
  });
});

describe("licences page", () => {
  const notices = readFileSync("public/third-party-notices.txt","utf8");
  const entries = Object.entries(delivered).flatMap(([licence,items])=>items.map(item=>[licence,...item] as const));

  it.each(entries)("%s %s %s matches the installed code and the full notices", (_licence,name,version) => {
    const plain = name.replace(" (Next.js copy)","");
    expect(notices).toContain(plain);
    const path = `node_modules/${plain}/package.json`;
    let installed:string|undefined;
    try { installed = JSON.parse(readFileSync(path,"utf8")).version; } catch { /* Bundled inside Next.js. */ }
    if (installed && plain === name) expect(version).toBe(installed);
    else if (!version.startsWith("in Next.js")) expect(notices).toContain(version);
    else expect(version).toBe("in Next.js "+JSON.parse(readFileSync("node_modules/next/package.json","utf8")).version);
  });

  it("covers every direct browser dependency", () => {
    const {dependencies} = JSON.parse(readFileSync("package.json","utf8"));
    const names = entries.map(([,name])=>name);
    for (const name of Object.keys(dependencies).filter(name=>name !== "server-only")) expect(names).toContain(name);
  });
});
