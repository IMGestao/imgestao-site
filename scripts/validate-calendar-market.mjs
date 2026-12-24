import assert from "node:assert/strict";
import {existsSync,readFileSync} from "node:fs";
import {gunzipSync} from "node:zlib";
import {createHash} from "node:crypto";
import {validateCalendar,calendarCounts} from "../src/features/observatorio/calendarMarket.js";
import {isPublicLink} from "../src/features/observatorio/marketRegionNews.js";

const root=new URL("../public/observatorio/market/calendar-2026/",import.meta.url);
const manifest=new URL("manifest.json",root);
if(existsSync(manifest)){
  const data=JSON.parse(readFileSync(manifest,"utf8"));
  assert.ok(validateCalendar(data),"Annual manifest must reconcile");
  const observed=new Map(),urls=new Set();
  let total=0,withheld=0;
  for(const [key,entry] of Object.entries(data.files)){
    const [month,region]=key.split(":");
    let subtotal=0;
    for(const part of entry.chunks){
      const raw=readFileSync(new URL(part.file,root));
      assert.equal(createHash("sha256").update(raw).digest("hex"),part.sha256);
      const rows=JSON.parse(gunzipSync(raw));
      assert.equal(rows.length,part.count);
      for(const row of rows){
        assert.ok([7,8,9].includes(row.length));
        if(row.length===9)assert.equal(row[8],"ai_candidate");
        assert.ok(row[6].startsWith(data.months[+month]+"-"));
        assert.ok(row[6]>=data.periodStart&&row[6]<=data.periodEnd);
        assert.ok(row[0]===null||isPublicLink(row[0]));
        assert.ok(row[1]===null||(typeof row[1]==="string"&&row[1].length<=300));
        assert.ok(Number.isInteger(row[2])&&row[2]>0&&row[2]<=2**data.agencies.length-1);
        assert.ok(Array.isArray(row[3])&&Array.isArray(row[5]));
        assert.ok(row[3].every(country=>!row[5].includes(country)));
        if(row[0]){assert.ok(!urls.has(row[0]),"Duplicate URL across annual groups");urls.add(row[0])}else withheld++;
        const cell=[+month,row[2],region].join(":");
        observed.set(cell,(observed.get(cell)||0)+1);
        subtotal++;total++;
      }
    }
    assert.equal(subtotal,entry.count);
  }
  assert.equal(total,data.total);assert.equal(withheld,data.withheld);
  assert.equal(observed.size,data.cells.length);
  for(const [month,mask,region,n] of data.cells)assert.equal(observed.get([month,mask,region].join(":")),n);
  assert.equal(Object.values(calendarCounts(data)).reduce((a,b)=>a+b,0),data.total);
  for(const agency of ["all",...data.agencies.map(a=>a.id)]){
    for(let start=0;start<data.months.length;start++)for(let end=start;end<data.months.length;end++){
      const expected=Object.fromEntries(data.regionCodes.map(code=>[code,0]));
      for(let month=start;month<=end;month++)for(const [code,n] of Object.entries(calendarCounts(data,String(month),agency)))expected[code]+=n;
      assert.deepEqual(calendarCounts(data,[start,end],agency),expected);
    }
  }
  console.log("CALENDAR_PERIOD_RANGES_VALIDATED");
  if(data.pilot){
    assert.equal(data.baselineTotal,921100);
    assert.equal(data.pilotTotal,227);
    assert.equal(data.total,921327);
    assert.equal(data.agencies.length,20);
    const pilots=data.agencies.filter(agency=>agency.coverage==="pilot");
    assert.equal(pilots.length,14);
    assert.equal(pilots.filter(agency=>agency.enabled).length,11);
    assert.equal(pilots.reduce((sum,agency)=>sum+agency.validatedCount,0),227);
    for(const agency of pilots){
      const count=Object.values(calendarCounts(data,"all",agency.id)).reduce((sum,n)=>sum+n,0);
      assert.equal(count,agency.validatedCount);
      assert.equal(agency.enabled,count>0);
    }
    console.log("CANDIDATE_INTEGRATION_VALIDATED",data.pilotTotal,"AGENCIES",data.agencies.length);
  }
  console.log("CALENDAR_VIEW_VALIDATED",total,"PUBLIC_LINKS",urls.size,"WITHHELD",withheld);
}
