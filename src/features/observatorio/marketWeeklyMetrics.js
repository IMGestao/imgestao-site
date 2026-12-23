// The public projection is aggregate-only. Agency, IPTC, day and relevance are separate marginal distributions.
const safeCount=n=>Number.isSafeInteger(n)&&n>=0;
export const relevanceLabels={
  strategic_candidate:"Com candidato estratégico",
  no_candidate:"Sem candidato estratégico",
  review:"Em revisão",
  insufficient_metadata:"Metadados insuficientes"
};
export function validateWeekly(edition,topics){
  const n=edition?.total;
  if(!safeCount(n)||n===0||!Array.isArray(topics)||topics.length!==19)return false;
  const partition=(rows,key,length)=>Array.isArray(rows)&&rows.length===length&&
    rows.every(r=>typeof r[key]==="string"&&r[key].length>0&&safeCount(r.count))&&
    new Set(rows.map(r=>r[key])).size===length&&rows.reduce((sum,r)=>sum+r.count,0)===n;
  if(!partition(edition.agencies,"id",6)||!partition(edition.categories,"label",17)||!partition(edition.daily,"date",7))return false;
  if(edition.periodStart!==edition.daily[0].date||edition.periodEnd!==edition.daily.at(-1).date||
    !edition.daily.every((r,i)=>/^\d{4}-\d{2}-\d{2}$/.test(r.date)&&Date.parse(r.date)===Date.parse(edition.periodStart)+i*86400000))return false;
  const ids=topics.map(t=>t.id),c=edition.candidates,r=edition.relevance;
  if(!c||Object.keys(c).length!==19||!ids.every(id=>safeCount(c[id]))||!r||
    Object.keys(r).length!==4||!Object.keys(relevanceLabels).every(k=>safeCount(r[k]))||
    Object.values(r).reduce((a,b)=>a+b,0)!==n)return false;
  const incidences=Object.values(c).reduce((a,b)=>a+b,0);
  return Object.values(c).every(v=>v<=r.strategic_candidate)&&incidences>=r.strategic_candidate&&
    edition.references?.publishable===false&&edition.references.status==="private_pending_approval"&&
    edition.references.residualCount===n-r.strategic_candidate&&edition.references.unlinked===0;
}
export function weeklySelections(edition){
  return [
    ...edition.agencies.map(r=>({key:"agency:"+r.id,dimension:"Agência",label:r.name,count:r.count})),
    ...edition.categories.map(r=>({key:"category:"+r.label,dimension:"Assunto IPTC",label:r.name,count:r.count})),
    ...edition.daily.map(r=>({key:"day:"+r.date,dimension:"Dia observado",label:r.date.split("-").reverse().join("/"),count:r.count})),
    ...Object.entries(relevanceLabels).map(([key,label])=>({key:"status:"+key,dimension:"Aderência à IM",label,count:edition.relevance[key]}))
  ];
}
export function weeklySelection(edition,key){
  return weeklySelections(edition).find(r=>r.key===key)||null;
}

export const emptyWeekFilters={agency:"all",category:"all",day:"all",status:"all"};
export const regionCodes=["NA","CA","SA","EU","AF","AS","OC","AN","XX"];
export function validateRegions(geo,cube){
  const e=geo?.evidence;
  return geo?.schema===1&&geo.cubeSha256===cube.sourceSha256&&
    JSON.stringify(geo.codes)===JSON.stringify(regionCodes)&&
    Array.isArray(geo.rows)&&geo.rows.length===cube.cells.length&&
    geo.rows.every((row,i)=>Array.isArray(row)&&row.length===regionCodes.length&&
      row.every(safeCount)&&row.reduce((sum,n)=>sum+n,0)===cube.cells[i][4])&&
    [e?.verified,e?.directory,e?.unknown].every(safeCount)&&
    e.verified+e.directory+e.unknown===cube.total&&
    geo.rows.reduce((sum,row)=>sum+row.at(-1),0)===e.unknown;
}

// Subject geography is a second, independent partition of the same weekly cube.
export function validateSubjectRegions(geo,cube){
  const e=geo?.evidence;
  return geo?.schema===2&&geo.basis==="subject"&&geo.method==="country_primary_v2"&&
    geo.cubeSha256===cube.sourceSha256&&/^[a-f0-9]{64}$/.test(geo.regionsSha256)&&
    JSON.stringify(geo.codes)===JSON.stringify(regionCodes)&&
    Array.isArray(geo.rows)&&geo.rows.length===cube.cells.length&&
    geo.rows.every((row,i)=>Array.isArray(row)&&row.length===regionCodes.length&&
      row.every(safeCount)&&row.reduce((sum,n)=>sum+n,0)===cube.cells[i][4])&&
    [e?.reviewed,e?.structured,e?.context,e?.event_location,e?.primary_subject,e?.context_refined,e?.ambiguous,e?.insufficient].every(safeCount)&&
    e.reviewed+e.structured+e.context+e.event_location+e.primary_subject+e.context_refined+e.ambiguous+e.insufficient===cube.total&&
    geo.refinement?.previousAmbiguous===1240&&geo.refinement.remaining===e.ambiguous&&
    geo.refinement.resolved===e.event_location+e.primary_subject+e.context_refined&&
    geo.refinement.resolved+geo.refinement.remaining===geo.refinement.previousAmbiguous&&
    geo.rows.reduce((sum,row)=>sum+row.at(-1),0)===e.ambiguous+e.insufficient&&
    Number.isSafeInteger(geo.source?.runId)&&geo.source.runId>0;
}

// The geographic panel keeps all alternatives visible. Other views use the selected region.
export function projectCube(cube,edition,filters=emptyWeekFilters,geo=null){
  const agency=Object.fromEntries(edition.agencies.map(r=>[r.id,0]));
  const category=Object.fromEntries(edition.categories.map(r=>[r.label,0]));
  const day=Object.fromEntries(edition.daily.map(r=>[r.date,0]));
  const status=Object.fromEntries(Object.keys(relevanceLabels).map(k=>[k,0]));
  let total=0;
  const regionIndex=geo?regionCodes.indexOf(filters.region):-1;
  const regions=Object.fromEntries(regionCodes.map(code=>[code,0]));
  for(const [i,[d,members,c,s,count]] of cube.cells.entries()){
    const date=edition.daily[d-1].date;
    if((filters.agency!=="all"&&!members.includes(filters.agency))||
       (filters.category!=="all"&&filters.category!==c)||
       (filters.day!=="all"&&filters.day!==date)||
       (filters.status!=="all"&&filters.status!==s))continue;
    if(geo)regionCodes.forEach((code,j)=>{regions[code]+=geo.rows[i][j]});
    const n=regionIndex<0?count:geo.rows[i][regionIndex];
    total+=n;for(const a of members)agency[a]+=n;
    category[c]+=n;day[date]+=n;status[s]+=n;
  }
  return geo?{total,agency,category,day,status,regions}:{total,agency,category,day,status};
}
export function validateCube(cube,edition,topics){
  if(!validateWeekly(edition,topics)||cube?.schema!==1||cube.total!==edition.total||
     cube.reference_publication_approved!==false||!Array.isArray(cube.period)||cube.period[0]!==edition.periodStart||
     cube.period[1]!==edition.periodEnd||!Array.isArray(cube.cells)||!cube.cells.length||
     JSON.stringify(cube.dimensions)!==JSON.stringify(["day","agency_memberships","category","status","count"]))return false;
  const agency=new Set(edition.agencies.map(r=>r.id)),category=new Set(edition.categories.map(r=>r.label));
  const seen=new Set();
  for(const cell of cube.cells){
    if(!Array.isArray(cell)||cell.length!==5)return false;
    const [d,members,c,s,n]=cell;
    if(!Number.isInteger(d)||d<1||d>7||!Array.isArray(members)||!members.length||new Set(members).size!==members.length||
       !members.every(a=>agency.has(a))||!category.has(c)||!Object.hasOwn(relevanceLabels,s)||!safeCount(n)||n===0)return false;
    const key=JSON.stringify([d,[...members].sort(),c,s]);
    if(seen.has(key))return false;
    seen.add(key);
  }
  const p=projectCube(cube,edition);
  return p.total===edition.total&&edition.agencies.every(r=>p.agency[r.id]===r.count)&&
    edition.categories.every(r=>p.category[r.label]===r.count)&&edition.daily.every(r=>p.day[r.date]===r.count)&&
    Object.entries(edition.relevance).every(([k,n])=>p.status[k]===n);
}


// The investigation describes the complete weekly edition, independently of UI filters.
export function validateGeographyAudit(audit,geo,cube){
  const count=n=>Number.isSafeInteger(n)&&n>=0;
  if(audit?.schema!==1||!geo||!cube||audit.cubeSha256!==geo.cubeSha256||
     audit.cubeSha256!==cube.sourceSha256||audit.edition!==cube.period?.join("/")||
     audit.total!==cube.total||!count(audit.total))return false;
  const b=audit.baseline,i=audit.investigation,e=geo.evidence;
  return !!b&&!!i&&!!e&&[b.verified,b.directory,b.unknown,i.domains,i.news,i.newLocations,
    i.unknown,i.accessUnavailable].every(count)&&
    b.verified===e.verified&&b.directory===e.directory&&b.unknown===e.unknown&&
    b.verified+b.directory+b.unknown===audit.total&&i.news===b.unknown&&
    i.unknown+i.accessUnavailable+i.newLocations===i.news&&i.domains<=i.news&&
    typeof audit.source?.reportSha256==="string"&&/^[a-f0-9]{64}$/.test(audit.source.reportSha256)&&
    Number.isSafeInteger(audit.source.runId)&&audit.source.runId>0;
}
