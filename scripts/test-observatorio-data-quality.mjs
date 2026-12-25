import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {auditAfp} from "./audit-observatorio-data.mjs";

const source=JSON.parse(readFileSync(new URL("../src/features/observatorio/afp-display.json",import.meta.url)));
test("matriz AFP concilia e sinaliza ausencia de links",()=>{
  const report=auditAfp(source);
  assert.equal(report.status,"passed");
  assert.equal(report.metrics.urls,102649);
  assert.equal(report.metrics.matches,499);
  assert.equal(report.referenceTraceability.status,"not_verified");
});
test("alteracao do total anual bloqueia qualidade",()=>{
  const changed=structuredClone(source);
  changed.rows[12][2]++;
  assert.equal(auditAfp(changed).status,"blocked");
});
test("incidencia maior que total bloqueia qualidade",()=>{
  const changed=structuredClone(source);
  changed.rows[12][3]=changed.rows[12][2]+1;
  assert.equal(auditAfp(changed).status,"blocked");
});

test("referencias individuais da edicao reconciliam com a matriz",()=>{
  const references=JSON.parse(readFileSync(new URL("../src/features/observatorio/afp-references.json",import.meta.url)));
  const report=auditAfp(source,undefined,references);
  assert.equal(report.status,"passed");
  assert.equal(report.referenceTraceability.status,"verified");
  assert.equal(report.referenceTraceability.recovered,499);
  assert.equal(report.referenceTraceability.withoutTitle,163);
});

import {topics} from "../src/features/observatorio/topics.js";
import {validateWeekly,weeklySelection} from "../src/features/observatorio/marketWeeklyMetrics.js";
const weekly=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-weekly-summary.json",import.meta.url)));
test("weekly agency, IPTC, daily and relevance partitions reconcile independently",()=>{
  assert.equal(validateWeekly(weekly,topics),true);
  assert.equal(weekly.total,14203);
  assert.equal(weekly.references.residualCount,14185);
  assert.equal(weekly.relevance.strategic_candidate,18);
  assert.equal(Object.values(weekly.candidates).reduce((a,b)=>a+b,0),19);
  assert.equal(weekly.references.publishable,false);
});
test("reject inconsistent weekly partitions and an unauthorized projection",()=>{
  for(const mutate of [
    e=>e.agencies[0].count++,
    e=>e.categories[1].label=e.categories[0].label,
    e=>e.daily[1].date=e.daily[0].date,
    e=>e.relevance.review--,
    e=>e.references.residualCount++,
    e=>e.references.publishable=true,
    e=>e.candidates["TOP-001"]=19
  ]){
    const copy=structuredClone(weekly);mutate(copy);assert.equal(validateWeekly(copy,topics),false);
  }
});
test("drill-down supports only observed independent groups, not invented intersections",()=>{
  assert.equal(weeklySelection(weekly,"agency:ap").count,3840);
  assert.equal(weeklySelection(weekly,"category:politics").count,4479);
  assert.equal(weeklySelection(weekly,"day:2026-11-04").count,2646);
  assert.equal(weeklySelection(weekly,"status:no_candidate").count,13733);
  assert.equal(weeklySelection(weekly,"agency:ap&category:politics"),null);
});

import {validateCube,projectCube,emptyWeekFilters} from "../src/features/observatorio/marketWeeklyMetrics.js";
const cube=JSON.parse(readFileSync(new URL("../src/features/observatorio/market-weekly-cube.json",import.meta.url)));
test("verified cube reconciles all four dimensions and rejects corrupt cells",()=>{
  assert.equal(validateCube(cube,weekly,topics),true);
  assert.equal(cube.cells.length,812);
  for(const change of [d=>d.cells[0][4]++,d=>d.cells.push(d.cells[0]),d=>d.cells[0][1]=["unknown"],d=>d.cells[0][3]="unknown",d=>d.reference_publication_approved=true]){
    const copy=structuredClone(cube);change(copy);
    assert.equal(validateCube(copy,weekly,topics),false);
  }
});
test("verified combined filters reproduce the stored intersections",()=>{
  const filter={...emptyWeekFilters,agency:"ap",category:"politics"};
  assert.equal(projectCube(cube,weekly,filter).total,1562);
  assert.equal(projectCube(cube,weekly,{...filter,day:"2026-11-04",status:"no_candidate"}).total,499);
  assert.equal(projectCube(cube,weekly,{...filter,day:"2026-11-04",status:"review"}).total,0);
});
