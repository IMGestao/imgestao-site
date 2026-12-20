import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {readEdition,seriesFor} from "../src/features/observatorio/afpMetrics.js";
import {topics} from "../src/features/observatorio/topics.js";
import {validateAfpReferences} from "../src/features/observatorio/afpReferences.js";

export function auditAfp(data, taxonomy=topics, referenceData=null) {
  const errors=[];
  const check=(condition,code)=>{if(!condition)errors.push(code)};
  let edition;
  try {edition=readEdition(data,taxonomy)} catch(e) {
    return {status:"blocked",errors:["invalid_edition"],details:String(e.message)};
  }
  const rows=edition.rows;
  check(rows.length===24,"wrong_month_count");
  const monthly=seriesFor(edition,0,11);
  const total=(key)=>monthly.reduce((sum,row)=>sum+row[key],0);
  const urls=total("urls"),matches=total("matches");
  check(urls===102649,"unexpected_annual_url_total");
  check(matches===499,"unexpected_annual_match_total");
  check(monthly.every(row=>row.counts.every(n=>n<=row.matches)),"topic_exceeds_matches");
  check(monthly.every(row=>row.axes.every(n=>n<=row.matches)),"axis_exceeds_matches");
  check(monthly.every(row=>row.matches<=row.urls),"matches_exceed_urls");
  check(rows.every(row=>row.axes.every((n,i)=>n<=row.counts.reduce((sum,count,j)=>sum+(taxonomy[j].axis===i?count:0),0))),"axis_exceeds_topic_incidence");
  const matchedGroups=rows.filter(row=>row.matches>0).length;
  let referenceTraceability={status:"not_verified",reason:"A matriz agregada não comprova a disponibilidade de URLs individuais."};
  if(referenceData&&referenceData.status!=="pending"){
    const valid=validateAfpReferences(referenceData,edition,taxonomy);
    check(valid,"invalid_individual_references");
    if(valid)referenceTraceability={status:referenceData.complete?"verified":"partial",expected:matches,recovered:referenceData.references.length,withoutTitle:referenceData.references.filter(r=>r.title===null).length,articleReachabilityVerified:false,semanticValidation:false};
  }
  return {status:errors.length?"blocked":"passed",errors,metrics:{urls,matches,months:monthly.length,topics:taxonomy.length,channels:2,monthsWithMatches:monthly.filter(r=>r.matches>0).length},referenceTraceability,matchedGroups};
}

if(process.argv[1]&&import.meta.url===new URL("file://"+process.argv[1]).href){
  const data=JSON.parse(readFileSync(new URL("../src/features/observatorio/afp-display.json",import.meta.url)));
  const references=JSON.parse(readFileSync(new URL("../src/features/observatorio/afp-references.json",import.meta.url)));
  const report=auditAfp(data,topics,references);
  console.log(JSON.stringify(report,null,2));
  if(report.status!=="passed")process.exitCode=1;
}
