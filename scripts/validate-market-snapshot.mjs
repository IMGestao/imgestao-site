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

import {validateCube} from "../src/features/observatorio/marketWeeklyMetrics.js";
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
