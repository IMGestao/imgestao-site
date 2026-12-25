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

import {isPublicLink,unpackRegion,selectRegionNews} from "../src/features/observatorio/marketRegionNews.js";
const regionRoot=new URL("../public/observatorio/market/weekly-202611/",import.meta.url);
const index=JSON.parse(readFileSync(new URL("manifest.json",regionRoot)));
assert.equal(index.total,weekly.total);
assert.equal(index.cubeSha256,cube.sourceSha256);
assert.equal(index.projection,"public_link_metadata_preview");
assert.deepEqual(index.period,cube.period);
assert.deepEqual(Object.keys(index.regions).sort(),[...regionCodes].sort());
const globalLinks=new Set();
let totalRows=0,titleCount=0,withheld=0;
for(const code of regionCodes){
  const bytes=readFileSync(new URL(code+".json",regionRoot));
  const data=JSON.parse(bytes),meta=index.regions[code];
  assert.equal(createHash("sha256").update(bytes).digest("hex"),meta.sha256);
  assert.equal(data.regionsSha256,index.regionsSha256);
  const records=unpackRegion(data,code,cube,geo);
  assert.equal(records.length,full.regions[code]);
  assert.equal(records.length,meta.count);
  assert.equal(records.filter(r=>r[1]).length,meta.links);
  assert.equal(records.filter(r=>r[2]).length,meta.titles);
  totalRows+=records.length;titleCount+=meta.titles;withheld+=meta.count-meta.links;
  for(const row of records)if(row[1]){
    if(globalLinks.has(row[1]))throw Error("URL duplicada entre regiões");
    globalLinks.add(row[1]);
  }
  assert.equal(selectRegionNews(records,cube,weekly,emptyWeekFilters).length,meta.count);
  for(const [dimension,values] of Object.entries({agency:full.agency,category:full.category,day:full.day,status:full.status})){
    for(const value of Object.keys(values)){
      const filters={...emptyWeekFilters,[dimension]:value,region:code};
      assert.equal(selectRegionNews(records,cube,weekly,filters).length,projectCube(cube,weekly,filters,geo).total);
    }
  }
  const joint={...emptyWeekFilters,agency:"ap",category:"politics",day:"2026-11-04",region:code};
  assert.equal(selectRegionNews(records,cube,weekly,joint).length,projectCube(cube,weekly,joint,geo).total);
  assert.throws(()=>unpackRegion({...data,records:[...records,[0,"javascript:alert(1)",null]]},code,cube,geo));
  if(records.length)assert.throws(()=>unpackRegion({...data,records:records.slice(1)},code,cube,geo));
}
assert.equal(totalRows,weekly.total);
assert.equal(globalLinks.size+withheld,totalRows);
assert.equal(isPublicLink("https://a.com/article"),true);
for(const url of ["javascript:alert(1)","https://u:p@a.com/a","http://127.0.0.1/a","https://host.local/a"])
  assert.equal(isPublicLink(url),false);
console.log("REGION_NEWS_RECONCILED",totalRows,globalLinks.size,titleCount,withheld);

import {validateSubjectRegions} from "../src/features/observatorio/marketWeeklyMetrics.js";
const subjectGeo=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-weekly-subject-origins.json",import.meta.url)));
assert.equal(validateSubjectRegions(subjectGeo,cube),true);
assert.equal(validateSubjectRegions({...subjectGeo,cubeSha256:"other"},cube),false);
assert.equal(createHash("sha256").update(JSON.stringify(subjectGeo.rows)).digest("hex"),subjectGeo.regionsSha256);
const subjectRoot=new URL("../public/observatorio/market/weekly-202611-subject/",import.meta.url);
const subjectManifest=JSON.parse(readFileSync(new URL("manifest.json",subjectRoot)));
assert.equal(subjectManifest.total,weekly.total);
assert.equal(subjectManifest.basis,"subject");
assert.equal(subjectManifest.schema,2);
assert.equal(subjectManifest.regionsSha256,subjectGeo.regionsSha256);
const subjectFull=projectCube(cube,weekly,emptyWeekFilters,subjectGeo);
const subjectLinks=new Set(),methodCounts={reviewed:0,structured:0,context:0,event_location:0,primary_subject:0,context_refined:0,ambiguous:0,insufficient:0};
let subjectCount=0,subjectWithheld=0;
const exampleUrl="https://www.ewn.co.za/2026/11/06/dolly-partons-manager-drops-lawsuit-against-nephew-us-media";
let exampleRegion=null;
const primaryExamples=new Map();
for(const code of regionCodes){
  const bytes=readFileSync(new URL(code+".json",subjectRoot));
  const data=JSON.parse(bytes),meta=subjectManifest.regions[code];
  assert.equal(createHash("sha256").update(bytes).digest("hex"),meta.sha256);
  const records=unpackRegion(data,code,cube,subjectGeo);
  assert.equal(records.length,subjectFull.regions[code]);
  assert.equal(records.length,meta.count);
  assert.equal(records.filter(r=>r[1]).length,meta.links);
  subjectCount+=records.length;
  for(const row of records){
    methodCounts[row[4]]++;
    if(row[1]){
      assert.ok(!subjectLinks.has(row[1]));
      subjectLinks.add(row[1]);
      if(row[1].includes("indias-top-gas-importer-sets-eyes-on-us-lng")||row[1].includes("australia-to-join-indonesias-wildfire-waterbombing"))primaryExamples.set(row[1],{code,row});
      if(row[1]===exampleUrl){
        exampleRegion=code;assert.deepEqual(row[3],["US"]);assert.equal(row[4],"reviewed");
      }
    }else subjectWithheld++;
  }
  for(const [dimension,values] of Object.entries({agency:full.agency,category:full.category,day:full.day,status:full.status})){
    for(const value of Object.keys(values)){
      const filters={...emptyWeekFilters,[dimension]:value,region:code};
      assert.equal(selectRegionNews(records,cube,weekly,filters).length,projectCube(cube,weekly,filters,subjectGeo).total);
    }
  }
  const joint={...emptyWeekFilters,agency:"afp",category:"arts, culture, entertainment and media",day:"2026-11-06",region:code};
  assert.equal(selectRegionNews(records,cube,weekly,joint).length,projectCube(cube,weekly,joint,subjectGeo).total);
}
assert.equal(subjectCount,14203);
assert.equal(subjectWithheld,37);
assert.equal(subjectLinks.size,globalLinks.size);
assert.ok([...subjectLinks].every(url=>globalLinks.has(url)));
assert.deepEqual(methodCounts,subjectGeo.evidence);
assert.equal(exampleRegion,"NA");
const priorAfrica=JSON.parse(readFileSync(new URL("AF.json",regionRoot)));
assert.ok(priorAfrica.records.some(row=>row[1]===exampleUrl));
console.log("SUBJECT_GEOGRAPHY_APPROVED",subjectFull.regions,methodCounts,"DOLLY_AF_TO_NA");

const repairedAfrica=JSON.parse(readFileSync(new URL("AF.json",subjectRoot))).records;
assert.ok(!repairedAfrica.some(r=>r[2]?.startsWith("Arsenal gana en Liverpool")||r[2]?.startsWith("Négociations commerciales : réunion préparatoire")));
const repairedEurope=JSON.parse(readFileSync(new URL("EU.json",subjectRoot))).records;
assert.ok(repairedEurope.some(r=>r[2]?.startsWith("Arsenal gana en Liverpool")));
console.log("GEOGRAPHY_HOMONYM_REGRESSION_APPROVED");

const indiaExample=[...primaryExamples.entries()].find(([url])=>url==="https://www.thehindubusinessline.com/markets/commodities/indias-top-gas-importer-sets-eyes-on-us-lng-under-long-term-deal-with-qatar/article71660152.ece");
const australiaExample=[...primaryExamples.entries()].find(([url])=>url==="https://hot96.com/2026/11/04/australia-to-join-indonesias-wildfire-waterbombing-operations-disaster-agency-says/");
assert.ok(indiaExample&&australiaExample);
assert.equal(indiaExample[1].code,"AS");
assert.deepEqual(indiaExample[1].row[3],["IN"]);
assert.equal(indiaExample[1].row[4],"primary_subject");
assert.ok(["QA","US"].every(country=>indiaExample[1].row[5].includes(country)));
assert.equal(australiaExample[1].code,"AS");
assert.deepEqual(australiaExample[1].row[3],["ID"]);
assert.equal(australiaExample[1].row[4],"event_location");
assert.ok(australiaExample[1].row[5].includes("AU"));
console.log("PRIMARY_COUNTRY_RECONCILIATION_APPROVED",subjectGeo.refinement);

import "./validate-calendar-market.mjs";
