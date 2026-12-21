// Residual AFP coverage is not a twentieth strategic theme or a semantic rejection.
import {isSafeReferenceUrl} from "./afpReferences.js";

export function residualCount(edition,{start,end,channel="all"}={}){
  return edition.rows.filter(r=>(!start||r.month>=start)&&(!end||r.month<=end)&&
    (channel==="all"||r.channel===Number(channel))).reduce((n,r)=>n+r.urls-r.matches,0);
}

// A separately approved display projection; never infer individual links from aggregate counts.
export function validateResidualReferences(data,edition,candidates){
  if(data?.version!==1||data.basis!=="no_lexical_match"||!["partial","ready"].includes(data.status)||
     !Array.isArray(data.references))return false;
  const candidateIds=new Set(candidates.references.map(r=>r.id));
  const candidateUrls=new Set(candidates.references.map(r=>r.url));
  const seen=new Set(),urls=new Set(),groups=new Map();
  for(const r of data.references){
    if(typeof r.id!=="string"||!r.id||seen.has(r.id)||candidateIds.has(r.id)||!isSafeReferenceUrl(r.url)||
      urls.has(r.url)||candidateUrls.has(r.url)||!edition.months.includes(r.month)||![0,1].includes(r.channel)||
      !Array.isArray(r.topics)||r.topics.length!==0||
      (r.title!==null&&(typeof r.title!=="string"||!r.title.trim()||r.title.length>1200))||
      typeof r.date!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(r.date)||r.date.slice(0,7)!==r.month)return false;
    try{if(new Date(r.date+"T00:00:00Z").toISOString().slice(0,10)!==r.date)return false;}catch{return false;}
    seen.add(r.id);urls.add(r.url);
    const key=r.month+"|"+r.channel;groups.set(key,(groups.get(key)||0)+1);
  }
  return edition.rows.every(r=>{
    const count=groups.get(r.month+"|"+r.channel)||0;
    return data.status==="ready"?count===r.urls-r.matches:count<=r.urls-r.matches;
  });
}
