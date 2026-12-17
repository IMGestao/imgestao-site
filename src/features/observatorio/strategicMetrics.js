// One annual strategic projection of the audited academic edition. Never treat missing market as zero.
export function validateStrategic(d,summary,topics){
  const c=d?.classification;
  const ids=topics.map(t=>t.id);
  const n=x=>Number.isSafeInteger(x)&&x>=0;
  return d?.schemaVersion===1&&d.status==="technical_replay_verified_semantic_review_pending"&&d.source==="openalex"&&d.sourceRevision===summary.sourceRevision&&d.period?.start===summary.months[0]+"-01"&&d.period?.end===summary.months.at(-1)+"-"+String(new Date(Date.UTC(Number(summary.months.at(-1).slice(0,4)),Number(summary.months.at(-1).slice(5)),0)).getUTCDate()).padStart(2,"0")&&d.academicScope?.uniqueWorks===summary.works&&d.academicScope?.institutions===summary.institutions&&c?.semanticAcceptance===false&&n(c.candidateWorks)&&c.candidateWorks<=summary.works&&n(c.reviewSample)&&c.reviewSample<=summary.works&&n(c.incidences)&&c.topics&&ids.length===19&&new Set(ids).size===19&&Object.keys(c.topics).length===19&&ids.every(id=>n(c.topics[id])&&c.topics[id]<=c.candidateWorks)&&Object.values(c.topics).reduce((a,b)=>a+b,0)===c.incidences&&c.incidences>=c.candidateWorks;
}
export function strategicRows(d,summary,topics){
  const valid=validateStrategic(d,summary,topics);
  return topics.map(topic=>({topic,academic:valid?d.classification.topics[topic.id]:null,market:null}));
}
export function amount(row,origin){
  if(origin!=="all")return row[origin];
  const values=[row.academic,row.market].filter(v=>v!==null);
  return values.length?values.reduce((a,b)=>a+b,0):null;
}
export function total(rows,origin){
  const values=rows.map(row=>amount(row,origin));
  return values.length&&values.every(v=>v!==null)?values.reduce((a,b)=>a+b,0):null;
}
