// Editorial geography is an evidence-backed publisher attribute, not an agency attribute.
const names=new Intl.DisplayNames(["pt-BR"],{type:"region"});
const normalize=value=>typeof value==="string"?value.toLowerCase().replace(/[.]$/,"").replace(/^www[.]/,""):"";
export function publisherHost(url){
  try{return normalize(new URL(url).hostname);}catch{return "";}
}
export function buildPublisherIndex(catalog){
  const index=new Map();
  if(catalog?.version!==1||!Array.isArray(catalog.sources))return index;
  for(const row of catalog.sources){
    if(row.countryStatus!=="verified"||!row.name||!row.region||!/^([A-Z]{2})$/.test(row.country)||
      !Array.isArray(row.countryEvidence)||!row.countryEvidence.length||row.countryEvidence.some(s=>typeof s!=="string"||!s.startsWith("https://")))continue;
    const host=normalize(row.domain);
    if(!host||host!==row.domain||index.has(host))throw new Error("invalid publisher catalog identity");
    index.set(host,row);
  }
  return index;
}
export function publisherFor(url,index){
  const host=publisherHost(url), entry=index.get(host);
  return entry?{host,name:entry.name,country:entry.country,countryName:names.of(entry.country),region:entry.region,status:"verified"}:
    {host,name:host||"Veículo não identificado",country:"unknown",countryName:"Não verificado",region:"unknown",status:"unknown"};
}
export function publisherOptions(references,index,field){
  const counts=new Map();
  for(const r of references){
    const p=publisherFor(r.url,index),value=p[field];
    const label=field==="country"?p.countryName:field==="region"?(p.region==="unknown"?"Não verificada":p.region):p.name;
    const entry=counts.get(value)||{value,label,count:0};
    entry.count++;counts.set(value,entry);
  }
  return [...counts.values()].sort((a,b)=>a.value==="unknown"?1:b.value==="unknown"?-1:a.label.localeCompare(b.label,"pt-BR"));
}
const searchKey=s=>String(s||"").normalize("NFD").replace(/\p{Diacritic}/gu,"").toLowerCase().trim();
export function filterPublisherRefs(references,index,{country="all",region="all",publisher="all",search=""}={}){
  const query=searchKey(search);
  return references.filter(r=>{
    const p=publisherFor(r.url,index);
    return (country==="all"||country===p.country)&&(region==="all"||region===p.region)&&
      (publisher==="all"||publisher===p.host)&&(!query||searchKey([r.title,p.name,p.host].filter(Boolean).join(" ")).includes(query));
  });
}
