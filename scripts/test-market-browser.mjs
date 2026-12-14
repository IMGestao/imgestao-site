import assert from "node:assert/strict";
import {createRequire} from "node:module";
const require=createRequire(process.env.PLAYWRIGHT_ROOT+"/package.json");
const {chromium}=require("playwright-core");
const browser=await chromium.launch({channel:"chrome"});
try{
 for(const width of [390,820,1440]){
  const page=await browser.newPage({viewport:{width,height:900}});
  const errors=[];page.on("pageerror",e=>errors.push(e.message));
  await page.goto(process.env.PREVIEW+"/observatorio/");
  await page.getByRole("link",{name:"Informações de mercado",exact:true}).click();
  await page.locator(".market-dashboard").waitFor();
  assert.ok(await page.getByRole("heading",{name:"Base de mercado em preparação"}).isVisible());
  assert.equal(await page.locator("#market-kpi-0").innerText(),"Sem dados");
  await page.locator("#market-country").selectOption("BR");
  assert.equal(await page.locator("#market-source option").count(),4);
  await page.locator("#market-source").selectOption("tecnoblog.net");
  await page.locator("#market-theme").selectOption("inteligencia_artificial");
  assert.equal(await page.locator("#market-kpi-0").innerText(),"Sem dados");
  assert.ok((await page.locator("#market-sources").innerText()).includes("Tecnoblog"));
  await page.getByRole("button",{name:"Limpar filtros"}).click();
  assert.equal(await page.locator("#market-source option").count(),16);
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.locator('a[href="#market-sources"]').click();
  await page.waitForFunction(()=>document.querySelector("#market-sources").getBoundingClientRect().top>=document.querySelector(".rd-header").getBoundingClientRect().bottom-1);
  await page.screenshot({path:process.env.PLAYWRIGHT_ROOT+"/evidencias/market-"+width+".png",fullPage:true});
  await page.getByRole("link",{name:"Exploração acadêmica",exact:true}).click();
  await page.locator("#beta-institution").waitFor();
  assert.deepEqual(errors,[]);
  console.log("MARKET_DASHBOARD_APPROVED",width);
  await page.close();
 }
}finally{await browser.close()}
