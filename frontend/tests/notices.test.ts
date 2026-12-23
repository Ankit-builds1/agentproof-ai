import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const notices = readFileSync("public/third-party-notices.txt", "utf8");
const next = "node_modules/next/dist/";

// Next.js ships this code to browsers without listing it. A Next.js upgrade must fail here first.
describe("notices for code embedded in Next.js browser files", () => {
  it("names the exact core-js version in the polyfill bundle", () => {
    const bundle = readFileSync(`${next}build/polyfills/polyfill-nomodule.js`, "utf8");
    const version = /version:"([\d.]+)",mode:"global",copyright:"[^"]*Denis Pushkarev/.exec(bundle)?.[1];
    expect(version).toBeTruthy();
    expect(notices).toContain(`core-js ${version} | MIT`);
    expect(notices).toMatch(/Copyright \(c\) 2014-2024 Denis Pushkarev\s+Permission is hereby granted/);
  });

  it.each([
    ["shared/lib/mitt.js", "developit/mitt/blob/v1.1.3", "mitt 1.1.3 | MIT"],
    ["shared/lib/htmlescape.js", "zertosh/htmlescape/blob/0527ca7", "htmlescape 0527ca7 | MIT"],
    ["client/route-loader.js", "GoogleChromeLabs/quicklink/blob/453a661", "quicklink 453a661 | Apache-2.0"],
  ])("credits the origin of %s", (file, origin, heading) => {
    expect(readFileSync(next + file, "utf8")).toContain(origin);
    expect(notices).toContain(heading);
  });
});
