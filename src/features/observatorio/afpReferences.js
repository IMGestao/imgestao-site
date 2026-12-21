// Single, audited AFP display contract for both Observatory pages.
// The aggregate matrix is authoritative. Missing individual references do not change its counts.
export const isSafeReferenceUrl=value=>{
  if(typeof value!=="string"||!value||value.length>4096||/\s/.test(value)||value.includes(String.fromCharCode(92))||Array.from(value).some(c=>c.charCodeAt(0)<32||c.charCodeAt(0)===127))return false;
  try {
    const u=new URL(value);
    if(!["http:","https:"].includes(u.protocol)||!u.hostname||u.username||u.password||!["","80","443"].includes(u.port))return false;
    if(!/^[a-z0-9.-]+\.[a-z][a-z0-9-]*$/i.test(u.hostname)||/\.(local|localhost|internal|test|invalid|example|onion)$/i.test(u.hostname))return false;
    return !Array.from(u.searchParams.keys()).some(k=>/password|passwd|secret|token|signature|session|api[_-]?key|authorization|access[_-]?key/i.test(k));
  }catch{return false;}
};
export function validateAfpReferences(payload,edition,topics){
  if(payload?.version!==1||!["ready","partial"].includes(payload?.status)||typeof payload.complete!=="boolean"||
      (payload.status==="ready")!==payload.complete||!Array.isArray(payload.references))return false;
  const topicIds=new Set(topics.map(t=>t.id)),topicAxes=new Map(topics.map(t=>[t.id,t.axis]));
  const months=new Set(edition.months),ids=new Set(),urls=new Set(),monthly=new Map(),topicMonthly=new Map(),axisMonthly=new Map();
  const inc=(map,key)=>map.set(key,(map.get(key)||0)+1);
  for(const r of payload.references){
    if(typeof r.id!=="string"||!r.id||ids.has(r.id)||!isSafeReferenceUrl(r.url)||!months.has(r.month)||![0,1].includes(r.channel)||
       !Array.isArray(r.topics)||!r.topics.length||new Set(r.topics).size!==r.topics.length||r.topics.some(t=>!topicIds.has(t))||
       (r.title!==null&&(typeof r.title!=="string"||!r.title.trim()||r.title.length>1200))||
       (typeof r.date!=="string"||!/^\d{4}-\d{2}-\d{2}$/.test(r.date)||r.date.slice(0,7)!==r.month))return false;
    try{if(new Date(r.date+"T00:00:00Z").toISOString().slice(0,10)!==r.date)return false;}catch{return false;}
    const key=r.month+"|"+r.channel,urlKey=key+"|"+r.url;
    if(urls.has(urlKey))return false;
    urls.add(urlKey);ids.add(r.id);
    inc(monthly,key);
    for(const t of r.topics)inc(topicMonthly,key+"|"+t);
    for(const a of new Set(r.topics.map(t=>topicAxes.get(t))))inc(axisMonthly,key+"|"+a);
  }
  for(const row of edition.rows){
    const key=row.month+"|"+row.channel;
    const admissible=(n,expected)=>payload.complete?n===expected:n<=expected;
    if(!admissible(monthly.get(key)||0,row.matches))return false;
    for(let i=0;i<topics.length;i++)if(!admissible(topicMonthly.get(key+"|"+topics[i].id)||0,row.counts[i]))return false;
    for(let i=0;i<3;i++)if(!admissible(axisMonthly.get(key+"|"+i)||0,row.axes[i]))return false;
  }
  return true;
}
export function filterAfpReferences(payload,{start,end,channel="all",axis=null,topic=null}={},topics=[]){
  if(!["ready","partial"].includes(payload?.status))return [];
  const axisTopics=new Set(topics.filter(t=>axis===null||t.axis===axis).map(t=>t.id));
  return payload.references.filter(r=>(!start||r.month>=start)&&(!end||r.month<=end)&&
    (channel==="all"||r.channel===Number(channel))&&(!topic||r.topics.includes(topic))&&
    (axis===null||r.topics.some(t=>axisTopics.has(t))));
}
