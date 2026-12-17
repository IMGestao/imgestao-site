import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {topics} from "../src/features/observatorio/topics.js";
import {validateStrategic,strategicRows,amount,total} from "../src/features/observatorio/strategicMetrics.js";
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
