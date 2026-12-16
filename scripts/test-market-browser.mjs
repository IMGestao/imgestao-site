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
  assert.deepEqual(await page.locator(".beta04-kpis strong").allTextContents(),Array(4).fill("Sem dados"));
  const coverage=page.locator("#market-coverage");
  assert.match(await coverage.getByRole("heading").innerText(), /Cobertura do piloto.*Nov\/2026/);
  assert.equal(await coverage.locator("tbody tr").count(),15);
  assert.ok(await coverage.getByText("30 de 30 arquivos diários lidos.",{exact:false}).isVisible());
  assert.ok(await coverage.getByText("7 de 15 domínios candidatos apareceram no índice.",{exact:false}).isVisible());
  assert.match(await coverage.getByRole("row",{name:/Reuters/}).innerText(),/Sem registro em 30 dias lidos/);
  assert.match(await coverage.getByRole("row",{name:/TechCrunch/}).innerText(),/Detectado em 29 de 30 dias lidos/);
  assert.match(await coverage.getByRole("row",{name:/The Register/}).innerText(),/Detectado em 30 de 30 dias lidos/);
  assert.ok(await coverage.getByRole("link",{name:"Resultado do arquivo diário GKG"}).isVisible());
  assert.equal(await coverage.getByText("Validação pendente",{exact:true}).count(),15);
  assert.equal(await coverage.getByText("Amostra de 15 min · Detectado no índice",{exact:true}).count(),3);
  assert.match(await coverage.getByRole("row",{name:/TechCrunch/}).innerText(),/Detectado no índice/);
  assert.match(await coverage.getByRole("row",{name:/Tecnoblog/}).innerText(),/Sem registro na amostra/);
  assert.ok(await coverage.getByRole("link",{name:"Amostra complementar GKG"}).isVisible());
  assert.equal(await page.locator("#market-references .beta04-publications li").count(),0);
  assert.ok(await page.locator("#market-evolution").getByText("Série temporal indisponível.",{exact:false}).isVisible());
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
