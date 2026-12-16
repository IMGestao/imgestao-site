// Build compact, public rankings from the existing audited institutional aggregates.
// Each row is already deduplicated within its institution and node.
import assert from "node:assert/strict";
import {readFileSync,mkdirSync,writeFileSync,rmSync} from "node:fs";
import {fileURLToPath} from "node:url";
import path from "node:path";

const root=fileURLToPath(new URL("../",import.meta.url));
const base=path.join(root,"public/observatorio/beta04");
const src=path.join(root,"src/features/observatorio");
const read=p=>JSON.parse(readFileSync(p,"utf8"));
const summary=read(path.join(src,"beta04-summary.json"));
const edition=read(path.join(src,"openalex-annual.json"));
const index=read(path.join(src,"institution-filter-index.json"));
const hierarchy=read(path.join(base,"hierarchy.json"));
assert.equal(index.status,"ready");
assert.equal(index.sourceRevision,summary.sourceRevision);
assert.equal(hierarchy.sourceRevision,summary.sourceRevision);
assert.equal(hierarchy.taxonomySha256,summary.taxonomySha256);
assert.equal(edition.institutions.length,48);
assert.equal(new Set(edition.institutions.map(i=>i.id)).size,48);
assert.equal(index.institutions.length,48);
assert.equal(edition.uniqueWorks,summary.works);
const nodes=new Map(hierarchy.nodes.map(n=>[n.id,n]));
const ranks=new Map([["all",{}],...hierarchy.nodes.map(n=>[n.id,{}])]);
const validSeries=(series,upper)=>{
  assert.equal(series.length,summary.months.length);
  assert.ok(series.every((n,i)=>Number.isSafeInteger(n)&&n>=0&&n<=upper[i]));
};
let total=0;
for(const item of edition.institutions){
  assert.match(item.id,/^INST-\d+$/);
  const data=read(path.join(base,"institutions",item.id+".json"));
  assert.equal(data.institutionId,item.id);
  assert.equal(data.sourceRevision,summary.sourceRevision);
  assert.equal(data.taxonomySha256,summary.taxonomySha256);
  assert.deepEqual(data.months,summary.months);
  assert.equal(data.works,item.works);
  assert.equal(data.monthly.reduce((a,b)=>a+b,0),item.works);
  assert.equal(index.institutions.find(i=>i.id===item.id)?.works,item.works);
  validSeries(data.monthly,summary.monthly);
  ranks.get("all")[item.id]=data.monthly;
  total+=item.works;
  for(const node of data.nodes){
    assert.ok(nodes.has(node.id));
    assert.ok(!Object.hasOwn(ranks.get(node.id),item.id));
    validSeries(node.monthly,nodes.get(node.id).monthly);
    validSeries(node.monthly,data.monthly);
    ranks.get(node.id)[item.id]=node.monthly;
  }
}
assert.equal(total,725045);
const target=path.join(base,"ranking");
rmSync(target,{recursive:true,force:true});
mkdirSync(target,{recursive:true});
for(const [nodeId,rows] of ranks){
  assert.match(nodeId,/^(all|exact|human|bio|[fsT]\d+)$/);
  const data=JSON.stringify({nodeId,sourceRevision:summary.sourceRevision,taxonomySha256:summary.taxonomySha256,months:summary.months,rows});
  writeFileSync(path.join(target,nodeId+".json"),data);
}
console.log("INSTITUTION_RANKING_APPROVED",ranks.size,total);
