// One annual strategic projection of the audited academic edition. Never treat missing market as zero.
export function validateStrategic(d,summary,topics){
  const c=d?.classification;
  const ids=topics.map(t=>t.id);
  const n=x=>Number.isSafeInteger(x)&&x>=0;
  return d?.schemaVersion===1&&d.status==="technical_replay_verified_semantic_review_pending"&&d.source==="openalex"&&d.sourceRevision===summary.sourceRevision&&d.period?.start===summary.months[0]+"-01"&&d.period?.end===summary.months.at(-1)+"-"+String(new Date(Date.UTC(Number(summary.months.at(-1).slice(0,4)),Number(summary.months.at(-1).slice(5)),0)).getUTCDate()).padStart(2,"0")&&d.academicScope?.uniqueWorks===summary.works&&d.academicScope?.institutions===summary.institutions&&c?.semanticAcceptance===false&&n(c.candidateWorks)&&c.candidateWorks<=summary.works&&n(c.reviewSample)&&c.reviewSample<=summary.works&&n(c.incidences)&&c.topics&&ids.length===19&&new Set(ids).size===19&&Object.keys(c.topics).length===19&&ids.every(id=>n(c.topics[id])&&c.topics[id]<=c.candidateWorks)&&Object.values(c.topics).reduce((a,b)=>a+b,0)===c.incidences&&c.incidences>=c.candidateWorks&&c.statusCounts&&Object.keys(c.statusCounts).length===3&&['candidato','sem_correspondencia','revisao_documental'].every(k=>n(c.statusCounts[k]))&&c.statusCounts.candidato===c.candidateWorks&&Object.values(c.statusCounts).reduce((a,b)=>a+b,0)===summary.works;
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

export function validateStrategicMonthly(m,d,summary,topics){
  if(!validateStrategic(d,summary,topics)||m?.status!=="ready"||m.sourceRevision!==d.sourceRevision||!Array.isArray(m.rows)||m.rows.length!==summary.months.length)return false;
  const ids=topics.map(t=>t.id),keys=["candidato","sem_correspondencia","revisao_documental"];
  const n=x=>Number.isSafeInteger(x)&&x>=0;
  if(!m.rows.every((r,i)=>r.month===summary.months[i]&&r.works===summary.monthly[i]&&r.statusCounts&&Object.keys(r.statusCounts).length===3&&keys.every(k=>n(r.statusCounts[k]))&&keys.reduce((sum,k)=>sum+r.statusCounts[k],0)===r.works&&r.topics&&Object.keys(r.topics).length===19&&ids.every(id=>n(r.topics[id])&&r.topics[id]<=r.statusCounts.candidato)&&Object.values(r.topics).reduce((a,b)=>a+b,0)>=r.statusCounts.candidato))return false;
  return keys.every(k=>m.rows.reduce((s,r)=>s+r.statusCounts[k],0)===d.classification.statusCounts[k])&&ids.every(id=>m.rows.reduce((s,r)=>s+r.topics[id],0)===d.classification.topics[id]);
}
export function strategicPeriod(d,summary,topics,m,start=0,end=summary.months.length-1){
  if(!validateStrategicMonthly(m,d,summary,topics)){
    return start===0&&end===summary.months.length-1?strategicRows(d,summary,topics):topics.map(topic=>({topic,academic:null,market:null}));
  }
  return topics.map(topic=>({topic,academic:m.rows.slice(start,end+1).reduce((s,r)=>s+r.topics[topic.id],0),market:null}));
}
