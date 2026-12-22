import assert from "node:assert/strict";
import {createRequire} from "node:module";
const require=createRequire(process.env.PLAYWRIGHT_ROOT+"/package.json");
const {chromium}=require("playwright-core");
const browser=await chromium.launch({channel:"chrome"});
try{
 for(const width of [390,820,1440]){
  const page=await browser.newPage({viewport:{width,height:900}});
  const errors=[];page.on("pageerror",e=>errors.push(e.message));
  const waitWorkspace=async (title,selector)=>{
    await page.waitForFunction(({title,selector})=>document.querySelector(".obs-workspace-title")?.textContent?.trim()===title && !!document.querySelector(selector) && document.querySelector(".obs-workspace-nav [aria-current=page]")?.textContent?.trim()===title,{title,selector},{timeout:15000});
    assert.equal(await page.locator(".obs-workspace-title").innerText(),title);
  };
  const waitText=async(selector,expected)=>{
    await page.waitForFunction(({selector,expected})=>document.querySelector(selector)?.textContent?.trim()===expected,{selector,expected},{timeout:10000});
    assert.equal(await page.locator(selector).innerText(),expected);
  };
  try{
  await page.goto(process.env.PREVIEW+"/observatorio/");
  const primary=page.getByRole("navigation",{name:"Páginas do Observatório"});
  const modes=page.getByRole("navigation",{name:"Modos de exploração"});
  assert.equal(await primary.getByRole("link").count(),2);
  assert.equal(await modes.getByRole("link").count(),2);
  assert.equal(await page.locator(".obs-workspace-title").innerText(),"Inteligência do conhecimento");
  await page.evaluate(()=>{window.__observatorioSession="same-document"});
  await modes.getByRole("link",{name:"Informações de mercado",exact:true}).click();
  assert.equal(await page.evaluate(()=>window.__observatorioSession),"same-document");
  assert.equal(await page.locator("header.rd-header").count(),1);
  assert.equal(await page.locator(".obs-workspace-title").innerText(),"Inteligência do conhecimento");
  await page.locator(".market-dashboard").waitFor();
  const editorialLink=page.locator("#market-editorial-references").getByRole("link",{name:"Workflows: o que são e como estruturar fluxos de trabalho",exact:true});
  assert.ok(await editorialLink.isVisible());
  assert.equal(await editorialLink.getAttribute("href"),"https://www.estadao.com.br/educacao/blog-fundacao-vanzolini/workflows-o-que-sao-e-como-estruturar-fluxos-de-trabalho/");
  await waitText("#market-kpi-0","14.203");
  for(const [id,count] of [["market-agencies",6],["market-categories",17]]){
    const values=await page.locator("#"+id+" tbody td").allTextContents();
    assert.equal(values.length,count);
    assert.equal(values.reduce((sum,value)=>sum+Number(value.replaceAll(".","")),0),14203);
  }
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:process.env.PLAYWRIGHT_ROOT+"/evidencias/market-"+width+".png",fullPage:true});
  await page.getByRole("link",{name:"Exploração acadêmica",exact:true}).click();
  await page.locator("#beta-institution").waitFor();
  const academicWorks=await page.locator("#obs-period-total").innerText();
  assert.equal(academicWorks,"592.803");
  await waitText("#academic-edition-base",academicWorks);
  const coverageCounts=await page.locator("[data-coverage-status]").allTextContents();
  assert.deepEqual(coverageCounts,["86.331","407.479","98.993"]);
  await primary.getByRole("link",{name:"Temas estratégicos",exact:true}).click();
  await page.waitForURL("**/observatorio/temas/");
  await waitWorkspace("Temas estratégicos","#topic-bars");
  assert.equal(await page.locator(".obs-source-switch").count(),0);
  assert.equal(await page.evaluate(()=>window.__observatorioSession),"same-document");
  assert.equal(await page.locator("#topic-bars button").count(),19);
  assert.equal(await page.locator(".obs-axis-nav a").count(),4);
  assert.ok(await page.getByText("Classificação acadêmica ampliada — validação semântica pendente",{exact:true}).isVisible());
  await waitText("#strategy-academic-base",academicWorks);
  assert.deepEqual(await page.locator("[data-coverage-status]").allTextContents(),coverageCounts);
  await waitText("#strategy-total","101.219");
  await waitText("#strategy-academic-total","101.200");
  await waitText("#strategy-market-total","19");
  await page.getByRole("button",{name:"Conhecimento Acadêmico",exact:true}).click();
  await waitText("#strategy-total","101.200");
  assert.equal(await page.locator("#strategy-other-news").count(),0);
  await page.getByRole("button",{name:"Inteligência Artificial",exact:true}).click();
  await waitText(".obs-detail-highlight strong","51.639");
  assert.equal(await page.locator("#topic-bars button .obs-leaderboard-number").count(),19);
  await page.getByRole("button",{name:"Informações de Mercado",exact:true}).click();
  await waitText("#strategy-total","19");
  assert.ok(await page.locator("#strategy-market-references a").isVisible());
  await page.getByRole("button",{name:"Inteligência Artificial",exact:true}).click();
  await waitText(".obs-detail-highlight strong","3");
  assert.equal((await page.locator("#topic-bars .obs-leaderboard-number").allTextContents()).reduce((s,x)=>s+Number(x),0),19);
  await page.getByRole("button",{name:"Conhecimento Acadêmico",exact:true}).click();
  await page.locator(".obs-axis-nav a").nth(1).click();
  await page.waitForURL("**/observatorio/temas/?eixo=estrategia-e-execucao");
  await page.waitForFunction(()=>document.querySelectorAll("#topic-bars button").length===6 && document.querySelector(".obs-axis-nav a[aria-current=page]")?.getAttribute("href")?.includes("eixo=estrategia-e-execucao"));
  assert.equal(await page.locator("#topic-bars button").count(),6);
  await waitText("#strategy-total","16.781");
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:process.env.PLAYWRIGHT_ROOT+"/evidencias/temas-"+width+".png",fullPage:true});
  await page.goto(process.env.PREVIEW+"/observatorio/temas/");
  await waitWorkspace("Temas estratégicos","#topic-bars");
  assert.equal(await page.locator("#topic-bars button").count(),19);
  await waitText("#strategy-total","101.219");
  await page.goto(process.env.PREVIEW+"/observatorio/?dados=piloto&eixo=governanca-e-gestao");
  await page.waitForURL("**/observatorio/temas/?eixo=governanca-e-gestao");
  await waitWorkspace("Temas estratégicos","#topic-bars");
  await page.waitForFunction(()=>document.querySelectorAll("#topic-bars button").length===6 && document.querySelector(".obs-axis-nav a[aria-current=page]")?.getAttribute("href")?.includes("eixo=governanca-e-gestao"));
  assert.equal(await page.locator("#topic-bars button").count(),6);
  assert.match(await page.locator('meta[name=robots]').getAttribute("content"),/noindex/);
  await primary.getByRole("link",{name:"Inteligência do conhecimento",exact:true}).click();
  await page.waitForURL("**/observatorio/");
  await waitWorkspace("Inteligência do conhecimento","#beta-institution");
  assert.equal(await modes.getByRole("link").count(),2);
  await page.goBack();
  await waitWorkspace("Temas estratégicos","#topic-bars");
  await page.goForward();
  await waitWorkspace("Inteligência do conhecimento","#beta-institution");
  assert.deepEqual(errors,[]);
  console.log("MARKET_DASHBOARD_APPROVED",width);
  }catch(error){
    await page.screenshot({path:process.env.PLAYWRIGHT_ROOT+"/evidencias/market-failure-"+width+".png",fullPage:true}).catch(()=>{});
    console.error("WORKSPACE_FAILURE",width,page.url(),await page.locator(".obs-workspace-title").allTextContents());
    throw error;
  }finally{await page.close()}
 }
}finally{await browser.close()}
