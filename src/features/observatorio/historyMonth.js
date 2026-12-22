import {isSafeReferenceUrl} from "./afpReferences.js";

export function unpackMonth(rows,month,edition,candidates){
  const known=new Set(candidates.references.map(r=>r.url));
  const channels=[0,0];
  const references=rows.map(([date,channel,title,url,...extra],i)=>{
    if(extra.length||!date.startsWith(month+"-")||new Date(date).toISOString().slice(0,10)!==date||
       ![0,1].includes(channel)||typeof title!=="string"||!title.trim()||title.length>1200||
       known.has(url)||!isSafeReferenceUrl(url))throw Error("Referência histórica inválida");
    known.add(url);
    channels[channel]++;
    return {date,channel,title,url,month,id:month+"-"+i,topics:[]};
  });
  for(const channel of [0,1]){
    const r=edition.rows.find(row=>row.month===month&&row.channel===channel);
    if(!r||r.urls-r.matches!==channels[channel])throw Error("Cobertura mensal divergente");
  }
  return {references,status:"ready"};
}
