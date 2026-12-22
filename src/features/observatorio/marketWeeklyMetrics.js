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
