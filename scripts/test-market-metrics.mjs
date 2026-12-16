import {test} from "node:test";
import assert from "node:assert/strict";
import {validateMarket,marketMetrics} from "../src/features/observatorio/marketMetrics.js";
import {readFileSync} from "node:fs";
const pending=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-edition.json",import.meta.url)));
const approved={schemaVersion:2,status:"approved",countBasis:"publication_per_source",countryBasis:"publisher_origin_where_verified",dateBasis:"gal_index_date",coverageBasis:"observed_index_not_editorial_census",months:["2026-10","2026-11"],sources:[{id:"a",name:"A",country:"BR",countryStatus:"verified"},{id:"b",name:"B",country:"US",countryStatus:"verified"}],themes:[{id:"x",name:"X"},{id:"y",name:"Y"}],rows:[{month:"2026-10",source:"a",coverage:"observed",observedDays:["2026-10-01"],unclassified:0,total:3,themes:{x:3,y:2}},{month:"2026-10",source:"b",coverage:"observed",observedDays:["2026-10-01"],unclassified:0,total:5,themes:{x:2,y:3}},{month:"2026-11",source:"a",coverage:"observed",observedDays:["2026-11-01"],unclassified:0,total:4,themes:{x:1,y:4}},{month:"2026-11",source:"b",coverage:"observed",observedDays:["2026-11-01"],unclassified:0,total:0,themes:{x:0,y:0}}],references:[{id:"1",month:"2026-10",source:"a",themes:["x","y"],title:"Synthetic fixture",url:"https://example.org/a"}]};
const filters={start:"2026-10",end:"2026-11"};
test("pending is not zero or approved",()=>{
  assert.equal(validateMarket(pending),false);
  assert.equal(marketMetrics(pending,filters),null);
  assert.equal(pending.sources.length,15);
  assert.equal(pending.themes.length,3);
  assert.deepEqual(pending.rows,[]);
  assert.deepEqual(pending.references,[]);
});
test("coverage reports only index statuses for the pilot candidates",()=>{
  const coverage=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-coverage.json",import.meta.url)));
  assert.ok(pending.plannedMonths.includes(coverage.month));
  assert.deepEqual(Object.keys(coverage.sample.sources).sort(),pending.sources.map(({id})=>id).sort());
  const statuses=new Set(["index_observed","sample_not_observed","unverified","archive_gap"]);
  assert.ok(Object.values(coverage.sample.sources).every(status=>statuses.has(status)));
  const {daysRead,daysExpected,daysObserved}=coverage.dailyArchive;
  assert.equal(daysExpected,30);
  assert.equal(daysRead,daysExpected);
  assert.deepEqual(Object.keys(daysObserved).sort(),pending.sources.map(({id})=>id).sort());
  assert.ok(Object.values(daysObserved).every(days=>Number.isInteger(days)&&days>=0&&days<=daysRead));
  assert.equal(Object.values(daysObserved).filter(days=>days>0).length,7);
  assert.ok(coverage.evidence.every(({url})=>/^https:\/\/github\.com\/IMGestao\/imgestao-site\/actions\/runs\/\d+(?:\/artifacts\/\d+)?$/.test(url)));
});
test("editorial diagnostics account for every candidate without exposing item metadata",()=>{
  const {editorial}=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-coverage.json",import.meta.url)));
  assert.equal(editorial.evidence,"https://github.com/IMGestao/imgestao-site/issues/57");
  assert.deepEqual(Object.keys(editorial.reasons).sort(),pending.sources.map(({id})=>id).sort());
  assert.ok(Object.values(editorial.reasons).every(reason=>typeof reason==="string"&&reason.trim()&&!/https?:/i.test(reason)));
});
test("complete approved edition and overlapping topics",()=>{assert.equal(validateMarket(approved),true);const r=marketMetrics(approved,filters);assert.equal(r.total,12);assert.equal(r.byTheme.reduce((a,b)=>a+b.count,0),15);assert.deepEqual(r.monthly.map(m=>m.count),[8,4])});
test("intersect topic, country, period and source",()=>{const r=marketMetrics(approved,{...filters,country:"BR",source:"a",theme:"x",end:"2026-10"});assert.equal(r.total,3);assert.equal(r.byCountry[0].count,3);assert.equal(r.references.length,1);assert.equal(marketMetrics(approved,{...filters,country:"US",start:"2026-11"}).total,0)});
test("reject missing status, duplicate rows, inconsistent country and invalid counts",()=>{for(const d of [{...approved,rows:approved.rows.slice(1)},{...approved,rows:[...approved.rows,approved.rows[0]]},{...approved,sources:[{...approved.sources[0],countryStatus:"provisional"},approved.sources[1]]},{...approved,rows:[{...approved.rows[0],themes:{x:4,y:2}},...approved.rows.slice(1)]}])assert.equal(validateMarket(d),false)});

test("partial observed coverage is valid and unavailable is not zero",()=>{
 const partial={...approved,rows:approved.rows.map((r,i)=>i===1?{...r,coverage:"unavailable",observedDays:[],total:null,unclassified:null,themes:{x:null,y:null}}:r)};
 assert.equal(validateMarket(partial),true);
 const result=marketMetrics(partial,filters);
 assert.equal(result.total,7);
 assert.equal(result.coverage.observedSourceMonths,3);
 assert.equal(result.coverage.expectedSourceMonths,4);
 assert.equal(result.coverage.observedSourceDays,3);
 assert.equal(marketMetrics(partial,{...filters,source:"b",end:"2026-10"}).total,null);
 assert.equal(marketMetrics(partial,{...filters,source:"b",start:"2026-11"}).total,0);
 assert.equal(validateMarket({...partial,rows:partial.rows.map((r,i)=>i===1?{...r,total:0}:r)}),false);
});
