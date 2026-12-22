import {readFileSync} from "node:fs";
import {validateMarket} from "../src/features/observatorio/marketMetrics.js";

const snapshot = JSON.parse(readFileSync(
  new URL("../src/features/observatorio/market-edition.json", import.meta.url),
  "utf8",
));

if (!validateMarket(snapshot)) {
  const empty = values => Array.isArray(values) && values.length === 0;
  if (snapshot.status !== "pending" || !empty(snapshot.rows) || !empty(snapshot.references)) {
    throw new Error("A edição de mercado pendente deve conter apenas o catálogo e deixar as contagens e referências vazias.");
  }
}

import {createHash} from "node:crypto";
import assert from "node:assert/strict";
import {readEdition,seriesFor} from "../src/features/observatorio/afpMetrics.js";
import {topics} from "../src/features/observatorio/topics.js";
const bytes=readFileSync(new URL("../src/features/observatorio/afp-display.json",import.meta.url));
assert.equal(createHash("sha256").update(bytes).digest("hex"),"ef66a1530970a327412ba48e51412e58c0ae36f40b1820bad20690320ea4956f");
const edition=readEdition(JSON.parse(bytes),topics);
const annual=seriesFor(edition,0,11);
assert.equal(annual.reduce((s,r)=>s+r.urls,0),102649);
assert.equal(annual.reduce((s,r)=>s+r.matches,0),499);
assert.equal(annual.reduce((s,r)=>s+r.counts[12],0),239);
assert.equal(annual.flatMap(r=>r.counts).reduce((a,b)=>a+b,0),499);

import {validateWeekly} from "../src/features/observatorio/marketWeeklyMetrics.js";
const weekly=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-weekly-summary.json",import.meta.url)));
assert.equal(validateWeekly(weekly,topics),true,"Edição semanal multiagência inconsistente");

import {validateCube,validateRegions,emptyWeekFilters,projectCube,regionCodes} from "../src/features/observatorio/marketWeeklyMetrics.js";
const cube=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-weekly-cube.json",import.meta.url)));
assert.equal(validateCube(cube,weekly,topics),true,"Cruzamentos semanais inconsistentes");

import {unpackMonth} from "../src/features/observatorio/historyMonth.js";
const candidates=JSON.parse(readFileSync(new URL("../src/features/observatorio/afp-references.json",import.meta.url)));
const seen=new Set(candidates.references.map(r=>r.url));
assert.equal(seen.size,499);
for(const month of edition.months){
  const rows=JSON.parse(readFileSync(new URL("../public/observatorio/market/history-v1/"+month+".json",import.meta.url)));
  const monthData=unpackMonth(rows,month,edition,candidates);
  for(const r of monthData.references){
    if(seen.has(r.url))throw Error("URL repetida no histórico");
    seen.add(r.url);
  }
}
assert.equal(seen.size,102649);
console.log("HISTORY_DISPLAY_VERIFIED",seen.size);

const geo=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-weekly-origins.json",import.meta.url)));
assert.equal(validateRegions(geo,cube),true);
assert.equal(validateRegions({...geo,cubeSha256:"other"},cube),false);
assert.equal(validateRegions({...geo,rows:geo.rows.slice(1)},cube),false);
const invalid=structuredClone(geo);
invalid.rows[0][0]++;
assert.equal(validateRegions(invalid,cube),false);
const full=projectCube(cube,weekly,emptyWeekFilters,geo);
assert.deepEqual(full.regions,{NA:5012,CA:440,SA:1050,EU:4269,AF:108,AS:1581,OC:1,AN:0,XX:1742});
for(const [dimension,values] of Object.entries({agency:full.agency,category:full.category,day:full.day,status:full.status})){
  for(const [value,n] of Object.entries(values)){
    const filters={...emptyWeekFilters,[dimension]:value};
    const subset=projectCube(cube,weekly,filters,geo);
    assert.equal(Object.values(subset.regions).reduce((a,b)=>a+b,0),n);
    for(const region of regionCodes){
      const selected=projectCube(cube,weekly,{...filters,region},geo);
      assert.equal(selected.total,subset.regions[region]);
      assert.equal(Object.values(selected.day).reduce((a,b)=>a+b,0),selected.total);
      assert.equal(Object.values(selected.category).reduce((a,b)=>a+b,0),selected.total);
    }
  }
}
console.log("REGIONS_APPROVED",geo.rows.length,full.total,full.regions);


import {validateGeographyAudit} from "../src/features/observatorio/marketWeeklyMetrics.js";
const audit=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-geography-audit.json",import.meta.url)));
assert.equal(validateGeographyAudit(audit,geo,cube),true,"Revisão geográfica incompatível");
assert.equal(validateGeographyAudit({...audit,cubeSha256:"other"},geo,cube),false);
assert.equal(validateGeographyAudit({...audit,investigation:{...audit.investigation,unknown:0}},geo,cube),false);
assert.equal(validateGeographyAudit({...audit,baseline:{...audit.baseline,verified:0}},geo,cube),false);
console.log("GEOGRAPHY_AUDIT_APPROVED",audit.investigation);
