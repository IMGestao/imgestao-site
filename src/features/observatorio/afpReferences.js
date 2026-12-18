// AFP references are a separate, auditable dataset; aggregates never imply URL availability.
import {readEdition,seriesFor} from "./afpMetrics.js";

const validUrl=value=>{
  try {const u=new URL(value);return ["http:","https:"].includes(u.protocol)&&Boolean(u.hostname);}
  catch{return false;}
};
export function validateAfpReferences(payload,edition,topics){
  if(payload?.version!==1||payload?.status!=="ready"||!Array.isArray(payload.references)||!Array.isArray(topics))return false;
  const topicIds=new Set(topics.map(t=>t.id));
  const allowedMonths=new Set(edition.months);
  const ids=new Set(),monthly=new Map(),topicMonthly=new Map();
  for(const r of payload.references){
    if(typeof r.id!=="string"||!r.id||ids.has(r.id)||!validUrl(r.url)||
       !allowedMonths.has(r.month)||![0,1].includes(r.channel)||
       !Array.isArray(r.topics)||!r.topics.length||new Set(r.topics).size!==r.topics.length||
       r.topics.some(t=>!topicIds.has(t))||
       (r.title!==null&&typeof r.title!=="string")||
       (r.date!==null&&(typeof r.date!=="string"||!/^\\d{4}-\\d{2}-\\d{2}$/.test(r.date))))return false;
    ids.add(r.id);
    const key=r.month+"|"+r.channel;
    monthly.set(key,(monthly.get(key)||0)+1);
    for(const topic of r.topics){
      const tk=key+"|"+topic;
      topicMonthly.set(tk,(topicMonthly.get(tk)||0)+1);
    }
  }
  for(const row of edition.rows){
    const key=row.month+"|"+row.channel;
    // Publication references can be fewer than thematic incidences, never greater.
    if((monthly.get(key)||0)>row.matches)return false;
    for(let i=0;i<topics.length;i++){
      if((topicMonthly.get(key+"|"+topics[i].id)||0)>row.counts[i])return false;
    }
  }
  // Never label an incomplete recovery as fully reconciled.
  if(payload.complete===true){
    if(payload.references.length!==edition.rows.reduce((n,r)=>n+r.matches,0))return false;
    if(edition.rows.some(r=>(monthly.get(r.month+"|"+r.channel)||0)!==r.matches))return false;
  }
  return true;
}
export function filterAfpReferences(payload,{start,end,channel="all",axis=null,topic=null}={},topics=[]){
  if(payload?.status!=="ready")return [];
  const axisTopics=new Set(topics.filter(t=>axis===null||t.axis===axis).map(t=>t.id));
  return payload.references.filter(r=>(!start||r.month>=start)&&(!end||r.month<=end)&&
    (channel==="all"||r.channel===Number(channel))&&
    (!topic||r.topics.includes(topic))&&
    (axis===null||r.topics.some(t=>axisTopics.has(t))));
}
