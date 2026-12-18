import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {topics} from "../src/features/observatorio/topics.js";
import {validateStrategic,strategicRows,amount,total,validateStrategicMonthly,strategicPeriod} from "../src/features/observatorio/strategicMetrics.js";
const read=name=>JSON.parse(readFileSync(new URL("../src/features/observatorio/"+name,import.meta.url)));
const summary=read("beta04-summary.json"),d=read("strategic-academic-edition.json");
test("annual candidate projection reconciles with academic dashboard",()=>{
 assert.equal(validateStrategic(d,summary,topics),true);
 assert.equal(d.academicScope.uniqueWorks,592803);
 assert.equal(d.classification.candidateWorks,86331);
 const rows=strategicRows(d,summary,topics);
 assert.equal(total(rows,"academic"),101200);
 assert.equal(total(rows,"all"),101200);
 assert.equal(total(rows,"market"),null);
 assert.equal(amount(rows.find(r=>r.topic.id==="TOP-013"),"academic"),51639);
 assert.deepEqual([0,1,2].map(i=>total(rows.filter(r=>r.topic.axis===i),"academic")),[16781,13271,71148]);
});
test("reject mismatched edition, incomplete topics, false approval and invalid totals",()=>{
 for(const x of [{...d,sourceRevision:"other"},{...d,period:{...d.period,end:"2026-10-31"}},{...d,classification:{...d.classification,semanticAcceptance:true}},{...d,classification:{...d.classification,incidences:0}},{...d,classification:{...d.classification,topics:{}}}]){
 assert.equal(validateStrategic(x,summary,topics),false);
 assert.equal(total(strategicRows(x,summary,topics),"all"),null);
 }
 assert.equal(validateStrategic(d,{...summary,works:1},topics),false);
});

test("coverage reconciles all unique publications, without confusing candidates and incidences",()=>{
 assert.deepEqual(d.classification.statusCounts,{sem_correspondencia:407479,candidato:86331,revisao_documental:98993});
 assert.equal(Object.values(d.classification.statusCounts).reduce((a,b)=>a+b,0),592803);
 assert.equal(validateStrategic({...d,classification:{...d.classification,statusCounts:{...d.classification.statusCounts,candidato:86332}}},summary,topics),false);
});
test("monthly contract blocks invented or inconsistent recuts",()=>{
 const m=read("strategic-academic-monthly.json");
 if(m.status==="ready")assert.equal(validateStrategicMonthly(m,d,summary,topics),true);
 else {
 assert.equal(validateStrategicMonthly(m,d,summary,topics),false);
 assert.equal(total(strategicPeriod(d,summary,topics,m,0,0),"academic"),null);
 }
 assert.equal(total(strategicPeriod(d,summary,topics,m),"academic"),101200);
 const ids=topics.map(t=>t.id),small={...summary,works:12,institutions:48,months:["2025-12","2026-01"],monthly:[5,7]};
 const mini={...d,period:{start:"2025-12-01",end:"2026-01-31"},academicScope:{uniqueWorks:12,institutions:48},classification:{...d.classification,candidateWorks:2,incidences:3,reviewSample:1,statusCounts:{candidato:2,sem_correspondencia:7,revisao_documental:3},topics:Object.fromEntries(ids.map((id,i)=>[id,i===0?2:i===1?1:0]))}};
 const row=(month,works,statusCounts,counts)=>({month,works,statusCounts,topics:Object.fromEntries(ids.map((id,i)=>[id,counts[i]??0]))});
 const fixture={status:"ready",sourceRevision:d.sourceRevision,rows:[row("2025-12",5,{candidato:1,sem_correspondencia:3,revisao_documental:1},[1,1]),row("2026-01",7,{candidato:1,sem_correspondencia:4,revisao_documental:2},[1,0])]};
 assert.equal(validateStrategicMonthly(fixture,mini,small,topics),true);
 assert.equal(total(strategicPeriod(mini,small,topics,fixture,0,0),"academic"),2);
 assert.equal(total(strategicPeriod(mini,small,topics,fixture,1,1),"academic"),1);
 assert.equal(validateStrategicMonthly({...fixture,rows:[{...fixture.rows[0],works:4},fixture.rows[1]]},mini,small,topics),false);
});

test("AFP pilot reconciles both Observatorio pages against one source",async()=>{
 const {readEdition,seriesFor}=await import("../src/features/observatorio/afpMetrics.js");
 const afp=read("afp-display.json");
 const edition=readEdition(afp,topics);
 const rows=seriesFor(edition,0,11);
 const sum=key=>rows.reduce((n,r)=>n+r[key],0);
 assert.equal(sum("urls"),102649);
 assert.equal(sum("matches"),499);
 assert.equal(rows.reduce((n,r)=>n+r.counts[12],0),239);
 assert.deepEqual([0,1,2].map(i=>rows.reduce((n,r)=>n+r.axes[i],0)),[6,177,316]);
 assert.equal(total(strategicRows(d,summary,topics),"academic")+sum("matches"),101699);
 assert.equal(seriesFor(edition,0,11,"0").reduce((n,r)=>n+r.matches,0)+seriesFor(edition,0,11,"1").reduce((n,r)=>n+r.matches,0),499);
});
