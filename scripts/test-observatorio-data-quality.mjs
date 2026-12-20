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
