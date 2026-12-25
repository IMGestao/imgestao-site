import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {topics} from "../src/features/observatorio/topics.js";
import {readEdition} from "../src/features/observatorio/afpMetrics.js";
import {validateAfpReferences,filterAfpReferences} from "../src/features/observatorio/afpReferences.js";
const load=name=>JSON.parse(readFileSync(new URL("../src/features/observatorio/"+name,import.meta.url)));
const edition=readEdition(load("afp-display.json"),topics);
const real=load("afp-references.json");
const base={version:1,status:"partial",complete:false,references:[
 {id:"afp-1",url:"https://example.org/article-1",month:"2025-12",channel:1,title:null,date:"2025-12-15",topics:["TOP-013"]}
]};
test("individual references cannot exceed monthly, axis or thematic counts",()=>{
 assert.equal(validateAfpReferences(base,edition,topics),true);
 assert.equal(validateAfpReferences({...base,status:"ready",complete:true},edition,topics),false);
 assert.equal(validateAfpReferences({...base,references:[base.references[0],{...base.references[0],id:"2"}]},edition,topics),false);
 for(const url of ["javascript:alert(1)","https://afp.com@evil.org/x","https://afp.com/?token=private","https://127.0.0.1/x","https://afp.com/"+String.fromCharCode(92)+"foo"])
  assert.equal(validateAfpReferences({...base,references:[{...base.references[0],url}]},edition,topics),false);
 assert.equal(validateAfpReferences({...base,references:[{...base.references[0],topics:["TOP-999"]}]},edition,topics),false);
 assert.equal(validateAfpReferences({...base,references:[{...base.references[0],date:"2026-12-15"}]},edition,topics),false);
});
test("market and strategic filters use the same references",()=>{
 assert.equal(filterAfpReferences(base,{start:"2025-12",end:"2025-12",axis:2,topic:"TOP-013"},topics).length,1);
 assert.equal(filterAfpReferences(base,{start:"2026-01"},topics).length,0);
 assert.equal(filterAfpReferences(base,{channel:"0"},topics).length,0);
 assert.equal(filterAfpReferences(base,{axis:0},topics).length,0);
});
test("display edition is either explicitly pending or passes all reconciliation gates",()=>{
 if(real.status==="pending")assert.deepEqual(real,{version:1,status:"pending",complete:false,references:[]});
 else assert.equal(validateAfpReferences(real,edition,topics),true);
});

import {buildPublisherIndex,publisherFor,publisherOptions,filterPublisherRefs} from "../src/features/observatorio/publisherGeo.js";
const catalog=load("publisher-geography.json");
const index=buildPublisherIndex(catalog);
test("country is editorial origin of exact publisher, not agency or guessed suffix",()=>{
 assert.equal(publisherFor("https://www.em.com.br/noticias",index).country,"BR");
 assert.equal(publisherFor("https://www.freemalaysiatoday.com/story",index).country,"MY");
 assert.equal(publisherFor("https://afp.com/story",index).country,"unknown");
 assert.equal(publisherFor("https://unverified.com.br/article",index).country,"unknown");
 assert.equal(publisherFor("https://sub.em.com.br/article",index).country,"unknown");
 assert.equal(publisherFor("https://em.com.br.example.org/article",index).country,"unknown");
});
test("geography and text filters preserve actual references and totals",()=>{
 assert.equal(index.size,50);
 assert.equal(real.references.filter(r=>publisherFor(r.url,index).status==="verified").length,496);
 assert.equal(publisherOptions(real.references,index,"country").filter(o=>o.value!=="unknown").length,29);
 assert.equal(filterPublisherRefs(real.references,index,{country:"BR"}).length,119);
 assert.equal(filterPublisherRefs(real.references,index,{country:"unknown"}).length,3);
 assert.equal(filterPublisherRefs(real.references,index,{search:"Estado de Minas",publisher:"em.com.br"}).length,111);
 assert.equal(filterPublisherRefs(real.references,index,{region:"Ásia",country:"BR"}).length,0);
 assert.equal(publisherOptions(real.references,index,"country").reduce((n,o)=>n+o.count,0),499);
});

test("title projection retains all 499 references with 336 original or recovered headlines",()=>{
 assert.equal(real.references.length,499);
 assert.equal(real.references.filter(r=>r.title!==null).length,336);
});

import {residualCount,validateResidualReferences} from "../src/features/observatorio/marketResidual.js";
test("residual count is exclusive of matched URLs and respects channel and period",()=>{
 assert.equal(residualCount(edition),102150);
 assert.equal(residualCount(edition,{channel:"0"})+residualCount(edition,{channel:"1"}),102150);
 assert.equal(edition.months.reduce((n,month)=>n+residualCount(edition,{start:month,end:month}),0),102150);
});
test("residual links are independent, explicit and reconciled",()=>{
 const pending=load("afp-residual-references.json");
 assert.equal(validateResidualReferences(pending,edition,real),false);
 const candidate=real.references[0];
 const r={...candidate,id:"other-1",url:"https://news.example.org/other",topics:[]};
 const data={version:1,basis:"no_lexical_match",status:"partial",references:[r]};
 assert.equal(validateResidualReferences(data,edition,real),true);
 assert.equal(validateResidualReferences({...data,status:"ready"},edition,real),false);
 assert.equal(validateResidualReferences({...data,references:[{...r,url:candidate.url}]},edition,real),false);
 assert.equal(validateResidualReferences({...data,references:[{...r,topics:["TOP-013"]}]},edition,real),false);
 assert.equal(validateResidualReferences({...data,references:[{...r,url:"javascript:alert(1)"}]},edition,real),false);
 assert.equal(validateResidualReferences({...data,references:[r,{...r,id:"other-2"}]},edition,real),false);
 assert.equal(filterAfpReferences(data,{start:r.month,end:r.month,channel:String(r.channel)},topics).length,1);
});
