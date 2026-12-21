import { expect, type Page } from "@playwright/test";
import type { AxeResults } from "axe-core";

const axePath = require.resolve("axe-core/axe.min.js");

export async function inspectPage(page:Page,name:string) {
  const heading = await page.getByRole("heading",{level:1}).innerText();
  await expect(page).toHaveTitle(heading+" · AgentProof AI");
  if (!await page.evaluate(()=>"axe" in window)) await page.addScriptTag({path:axePath});
  for (const [device,width,height] of [["desktop",1440,990],["mobile",390,844],["narrow",320,740]] as const) {
    const label = name+"-"+device;
    await page.setViewportSize({width,height});
    await page.evaluate(async()=>{await document.fonts.ready;window.scrollTo(0,0);});
    expect.soft(await page.evaluate(()=>document.documentElement.scrollWidth),label).toBeLessThanOrEqual(width);
    if (device==="narrow") continue;
    await page.screenshot({path:"test-results/"+label+".png", fullPage:device==="mobile"});
    const violations = await page.evaluate(async()=>{
      const {axe} = window as unknown as {axe:{run:(opts:object)=>Promise<AxeResults>}};
      const audit = await axe.run({runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21a","wcag21aa"]}});
      return audit.violations.map(rule=>[rule.id,rule.nodes[0]?.target,rule.nodes[0]?.failureSummary]);
    });
    expect.soft(violations,label).toEqual([]);
  }
  await page.setViewportSize({width:1440,height:990});
}
