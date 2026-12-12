import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createRequire} from 'node:module';
const require=createRequire(process.env.PLAYWRIGHT_ROOT+'/package.json');
const {chromium}=require('playwright-core');
const read=path=>JSON.parse(readFileSync(path,'utf8'));
const base='public/observatorio/beta04/';
const edition=read('src/features/observatorio/openalex-annual.json');
const globalData=read(base+'hierarchy.json');
const index=read('src/features/observatorio/institution-filter-index.json');
assert.equal(index.status,'ready');
assert.equal(index.sourceRevision,globalData.sourceRevision);
assert.equal(index.institutions.length,48);
assert.equal(index.institutions.reduce((sum,i)=>sum+i.works,0),725045);
const all=edition.institutions.map(i=>{
  const data=read(base+'institutions/'+i.id+'.json');
  assert.equal(data.institutionId,i.id);
  assert.equal(data.works,i.works);
  assert.equal(data.monthly.reduce((sum,n)=>sum+n,0),i.works);
  assert.equal(data.sourceRevision,globalData.sourceRevision);
  return data;
});
const fmt=n=>new Intl.NumberFormat('pt-BR').format(n);
const pickMonth=async(page,side,value)=>{
  await page.locator('#obs-period-'+side).click();
  const panel=page.locator('#obs-period-month-panel');
  const year=value.slice(0,4);
  for(let attempt=0;attempt<20;attempt++){
    const shown=await panel.locator('[data-picker-year]').getAttribute('data-picker-year');
    if(shown===year)break;
    await panel.getByRole('button',{name:shown>year?'Ano anterior':'Próximo ano',exact:true}).click();
  }
  await panel.locator('[data-period-month="'+value+'"]').click();
  await panel.getByRole('button',{name:'Confirmar',exact:true}).click();
  assert.equal(await page.locator('#obs-period-'+side).getAttribute('data-value'),value);
};
const range=(arr,start,end)=>arr.slice(start,end+1).reduce((sum,n)=>sum+n,0);
const candidates=[edition.institutions.find(i=>i.name==='Universidade de São Paulo'),edition.institutions.find(i=>i.name==='Harvard University'),edition.institutions.find(i=>i.name==='Fundação Getulio Vargas')];
assert.ok(candidates.every(Boolean));
const browser=await chromium.launch({channel:'chrome'});
try{
  for(const width of [390,820,1440]){
    const page=await browser.newPage({viewport:{width,height:900}});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    const response=await page.goto(process.env.PREVIEW+'/observatorio/');
    assert.equal(response.status(),200);
    const select=page.locator('#beta-institution');
    await select.waitFor();
    assert.equal(await select.isEnabled(),true);
    assert.equal(await select.locator('option').count(),49);
    assert.equal(await select.inputValue(),'');
    assert.equal(await page.locator('#obs-period-total').innerText(),fmt(globalData.works));
    // Verify calendar layout, unavailable months, cancel, Escape and shortcuts.
    await page.locator('#obs-period-end').click();
    const panel=page.locator('#obs-period-month-panel');
    assert.equal(await panel.locator('[data-period-month]').count(),12);
    const lastMonth=globalData.months.at(-1);
    assert.ok(await panel.locator('[data-period-month="'+lastMonth.slice(0,4)+'-12"]').isDisabled());
    await panel.getByRole('button',{name:'Ano anterior',exact:true}).click();
    assert.ok(await panel.locator('[data-period-month="'+globalData.months[0].slice(0,4)+'-01"]').isDisabled());
    await panel.locator('[data-period-month="'+globalData.months[0]+'"]').click();
    await panel.getByRole('button',{name:'Cancelar',exact:true}).click();
    assert.equal(await page.locator('#obs-period-end').getAttribute('data-value'),lastMonth);
    await page.locator('#obs-period-start').click();
    await page.keyboard.press('Escape');
    assert.equal(await panel.count(),0);
    assert.equal(await page.locator('#obs-period-start').evaluate(el=>el===document.activeElement),true);
    for(const n of [3,6,12,0]){
      await page.locator('[data-period-preset="'+n+'"]').click();
      const startIndex=n===0?0:Math.max(0,globalData.months.length-n);
      assert.equal(await page.locator('#obs-period-start').getAttribute('data-value'),globalData.months[startIndex]);
      assert.equal(await page.locator('#obs-period-total').innerText(),fmt(range(globalData.monthly,startIndex,globalData.months.length-1)));
    }
    await pickMonth(page,'start',lastMonth);
    await page.locator('#obs-period-end').click();
    assert.ok(await panel.locator('[data-period-month="'+lastMonth.slice(0,4)+'-10"]').isDisabled());
    assert.ok(await panel.getByRole('button',{name:'Ano anterior',exact:true}).isDisabled());
    await panel.getByRole('button',{name:'Cancelar',exact:true}).click();
    await page.locator('[data-period-preset="0"]').click();
    console.log('MONTH_PICKER_APPROVED',width);

    for(const inst of candidates){
      const scoped=all.find(i=>i.institutionId===inst.id);
      await select.selectOption(inst.id);
      await page.waitForFunction(v=>document.querySelector('#obs-period-total')?.textContent===v,fmt(scoped.works));
      assert.ok((await page.locator('#beta-institution-scope').innerText()).includes(inst.name));
      for(const [area,series] of Object.entries(scoped.exclusive)){
        assert.equal(await page.locator('[data-area='+area+'] strong').innerText(),fmt(range(series,0,11)));
      }
      await pickMonth(page,'end',globalData.months[0]);
      await page.waitForFunction(v=>document.querySelector('#obs-period-total')?.textContent===v,fmt(scoped.monthly[0]));
      await pickMonth(page,'end',globalData.months.at(-1));
      const area=scoped.nodes.find(n=>n.level===1&&n.works>0);
      await page.locator('[data-area='+area.id+']').click();
      assert.equal(await page.locator('#obs-period-total').innerText(),fmt(area.works));
      let parent=area;
      let field;
      for(const level of [2,3,4]){
        const node=scoped.nodes.find(n=>n.parent===parent.id);
        assert.ok(node);
        await page.locator('#beta-level-'+level).selectOption(node.id);
        assert.equal(await page.locator('#obs-period-total').innerText(),fmt(node.works));
        if(level===2)field=node.id;
        parent=node;
      }
      const expected=read(base+'institution-references/'+inst.id+'/'+field+'.json')[parent.id];
      assert.ok(expected.length>0&&expected.length<=12);
      await page.waitForFunction(n=>document.querySelectorAll('#beta-publications li').length===n,expected.length);
      assert.deepEqual(await page.locator('#beta-publications li a,#beta-publications li strong').allTextContents(),expected.map(r=>r.title));
      await page.getByRole('button',{name:'Limpar filtros'}).click();
      await page.waitForFunction(v=>document.querySelector('#obs-period-total')?.textContent===v,fmt(globalData.works));
      assert.equal(await select.inputValue(),'');
    }
    await select.selectOption(candidates[0].id);
    await page.waitForFunction(v=>document.querySelector('#obs-period-total')?.textContent===v,fmt(candidates[0].works));
    await pickMonth(page,'end',globalData.months[0]);
    await select.selectOption(candidates[1].id);
    const second=all.find(i=>i.institutionId===candidates[1].id);
    await page.waitForFunction(v=>document.querySelector('#obs-period-total')?.textContent===v,fmt(second.monthly[0]));
    assert.equal(await page.locator('#obs-period-end').getAttribute('data-value'),globalData.months[0]);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert.deepEqual(errors,[]);
    console.log('INSTITUTION_BROWSER_APPROVED',width);
    await page.close();
  }
}finally{await browser.close()}
