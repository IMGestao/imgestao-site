// Public snapshot: each row counts unique canonical news for one source/month.
// Topic counts overlap. Never publish partial coverage as zero.
export const countryName=code=>code?new Intl.DisplayNames(["pt-BR"],{type:"region"}).of(code):"País a validar";
const integer=n=>Number.isSafeInteger(n)&&n>=0;
export function validateMarket(d){
  if(d?.schemaVersion!==1||d.status!=="approved"||d.countBasis!=="canonical_unique_news"||d.countryBasis!=="verified_publisher_origin"||d.dateBasis!=="publication_month"||!["months","sources","themes","rows","references"].every(k=>Array.isArray(d[k]))||!d.months.length||!d.sources.length||!d.themes.length)return false;
  const unique=a=>new Set(a).size===a.length;
  const {months,sources,themes}=d;
  if(!unique(months)||months.some(m=>!/^\d{4}-(0[1-9]|1[0-2])$/.test(m))||months.join()!==[...months].sort().join()||!unique(sources.map(s=>s.id))||!unique(themes.map(t=>t.id))||sources.some(s=>!s.id||!s.name||!/^[A-Z]{2}$/.test(s.country)||s.countryStatus!=="verified")||themes.some(t=>!t.id||!t.name))return false;
  const ids=new Set(sources.map(s=>s.id)),topics=new Set(themes.map(t=>t.id)),keys=new Set();
  for(const row of d.rows){
    const k=JSON.stringify([row.month,row.source]);
    if(keys.has(k)||!months.includes(row.month)||!ids.has(row.source)||!integer(row.total)||!row.themes||Object.keys(row.themes).length!==themes.length||Object.entries(row.themes).some(([id,n])=>!topics.has(id)||!integer(n)||n>row.total))return false;
    keys.add(k);
  }
  if(keys.size!==months.length*sources.length)return false;
  return unique(d.references.map(r=>r.id))&&d.references.every(r=>r.id&&months.includes(r.month)&&ids.has(r.source)&&typeof r.title==="string"&&r.title&&Array.isArray(r.themes)&&r.themes.every(t=>topics.has(t))&&typeof r.url==="string"&&/^https?:\/\//.test(r.url));
}
export function marketMetrics(d,{country="",source="",theme="",start,end}){
  if(!validateMarket(d))return null;
  const sources=d.sources.filter(s=>(!country||s.country===country)&&(!source||s.id===source));
  const ids=new Set(sources.map(s=>s.id)),months=d.months.filter(m=>m>=start&&m<=end);
  const rows=d.rows.filter(r=>ids.has(r.source)&&months.includes(r.month));
  const amount=r=>theme?r.themes[theme]||0:r.total;
  const sum=(a,f)=>a.reduce((n,r)=>n+f(r),0);
  const rank=a=>a.sort((x,y)=>y.count-x.count||x.name.localeCompare(y.name,"pt-BR"));
  const bySource=rank(sources.map(s=>({...s,count:sum(rows.filter(r=>r.source===s.id),amount)})));
  const byCountry=rank([...new Set(sources.map(s=>s.country))].map(id=>({id,name:countryName(id),count:sum(bySource.filter(s=>s.country===id),s=>s.count)})));
  const byTheme=rank(d.themes.filter(t=>!theme||t.id===theme).map(t=>({...t,count:sum(rows,r=>r.themes[t.id])})));
  return {total:sum(rows,amount),bySource,byCountry,byTheme,monthly:months.map(month=>({month,count:sum(rows.filter(r=>r.month===month),amount)})),references:d.references.filter(r=>ids.has(r.source)&&months.includes(r.month)&&(!theme||r.themes.includes(theme)))};
}
