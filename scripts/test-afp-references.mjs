import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {topics} from "../src/features/observatorio/topics.js";
import {readEdition} from "../src/features/observatorio/afpMetrics.js";
import {validateAfpReferences,filterAfpReferences} from "../src/features/observatorio/afpReferences.js";
const edition=readEdition(JSON.parse(readFileSync(new URL("../src/features/observatorio/afp-display.json",import.meta.url))),topics);
const base={version:1,status:"ready",complete:false,references:[
 {id:"afp-1",url:"https://example.org/article-1",month:"2025-12",channel:1,title:null,date:null,topics:["TOP-013"]}
]};
test("AFP references validate against existing monthly and thematic counts",()=>{
 assert.equal(validateAfpReferences(base,edition,topics),true);
 assert.equal(validateAfpReferences({...base,complete:true},edition,topics),false);
 assert.equal(validateAfpReferences({...base,references:[base.references[0],base.references[0]]},edition,topics),false);
 assert.equal(validateAfpReferences({...base,references:[{...base.references[0],url:"javascript:alert(1)"}]},edition,topics),false);
 assert.equal(validateAfpReferences({...base,references:[{...base.references[0],topics:["TOP-999"]}]},edition,topics),false);
 assert.equal(validateAfpReferences({...base,references:[{...base.references[0],month:"2024-01"}]},edition,topics),false);
});
test("AFP links obey same month, channel, axis and topic filters as dashboard",()=>{
 assert.equal(filterAfpReferences(base,{start:"2025-12",end:"2025-12",axis:2,topic:"TOP-013"},topics).length,1);
 assert.equal(filterAfpReferences(base,{start:"2026-01"},topics).length,0);
 assert.equal(filterAfpReferences(base,{channel:"0"},topics).length,0);
 assert.equal(filterAfpReferences(base,{axis:0},topics).length,0);
});
