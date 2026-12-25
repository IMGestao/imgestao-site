import assert from "node:assert/strict";
import {createRequire} from "node:module";
const require=createRequire(process.env.PLAYWRIGHT_ROOT+"/package.json");
const {chromium}=require("playwright-core");
const browser=await chromium.launch({channel:"chrome"});
try{
  for(const width of [390,820,1440]){
    const page=await browser.newPage({viewport:{width,height:900}});
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    await page.goto(process.env.PREVIEW+"/observatorio/?dados=mercado&revisao=1");
    await page.locator("#review-total").waitFor();
    const data=await page.evaluate(async()=>await(await fetch("/observatorio/market/review-v1/review.json")).json());
    assert.equal(data.status,"assisted_review_complete_human_validation_pending");
    assert.equal(data.humanValidated,false);
    assert.equal(data.indicatorsChanged,false);
    assert.equal(data.adoptionGate.approved,false);
    assert.equal(data.nextQueue.records,120);
    assert.equal(Object.keys(data.metrics.byAgency).length,6);
    assert.equal(Object.keys(data.metrics.byTheme).length,19);
    assert.equal(await page.locator("#review-total").innerText(),data.cases.length.toLocaleString("pt-BR"));
    assert.ok(data.cases.length>0&&data.cases.length<=300);
    assert.equal(Object.values(data.counts).reduce((a,b)=>a+b,0),data.cases.length);
    if(data.rounds){
      assert.equal(data.rounds.length,2);
      assert.equal(data.cases.length,236);
      await page.locator("#review-round").selectOption("2");
      assert.equal(await page.locator("#review-selected").innerText(),"120 notícias neste recorte");
      assert.ok((await page.locator("[data-review-case]").evaluateAll(items=>items.map(x=>x.dataset.reviewCase))).every(id=>id.startsWith("R2-")));
      await page.locator("#review-round").selectOption("all");
      assert.equal(data.shadowExperiment.status,"experimental_not_adopted");
      assert.equal(data.shadowExperiment.populationAccuracyAvailable,false);
    }
    await page.locator("#review-decision").selectOption("confirmed");
    const count=data.cases.filter(c=>c.review.strategicDecision==="confirmed").length;
    assert.equal(await page.locator("#review-selected").innerText(),count.toLocaleString("pt-BR")+" notícias neste recorte");
    const shown=await page.locator("[data-review-case]").count();
    assert.equal(shown,Math.min(15,count));
    for(const name of ["rejected","inconclusive"]){
      await page.locator("#review-decision").selectOption(name);
      assert.equal(await page.locator("[data-review-case]").count(),Math.min(15,data.counts[name]||0));
    }
    await page.locator("#review-decision").selectOption("all");
    const agency=data.cases[0].agencies[0];
    await page.locator("#review-agency").selectOption(agency);
    assert.equal(await page.locator("#review-selected").innerText(),data.cases.filter(c=>c.agencies.includes(agency)).length.toLocaleString("pt-BR")+" notícias neste recorte");
    assert.match(await page.locator("#review-acceptance").innerText(),/Validação humana independente pendente/);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.deepEqual(errors,[]);
    await page.screenshot({path:process.env.RUNNER_TEMP+"/qa/evidencias/contextual-review-"+width+".png",fullPage:true});
    if(data.rounds){
      await page.locator("#review-agency").selectOption("all");
      await page.locator("#review-round").selectOption("2");
      await page.locator("#review-shadow summary").click();
      await page.locator("#review-shadow").scrollIntoViewIfNeeded();
      assert.match(await page.locator("#review-shadow").innerText(),/12 associações concordantes/);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.screenshot({path:process.env.RUNNER_TEMP+"/qa/evidencias/contextual-review-round2-"+width+".png"});
    }
    console.log("CONTEXTUAL_REVIEW_BROWSER_APPROVED",width,data.cases.length);
    await page.close();
  }
}finally{await browser.close()}
