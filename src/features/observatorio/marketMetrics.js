// Observed publication per source; never merge vehicles or treat missing coverage as zero.
export const countryName=code=>code?new Intl.DisplayNames(["pt-BR"],{type:"region"}).of(code):"País a validar";
const integer=n=>Number.isSafeInteger(n)&&n>=0;
const unique=a=>new Set(a).size===a.length;
const validMonth=m=>typeof m==="string"&&/^\d{4}-(0[1-9]|1[0-2])$/.test(m);
const validDay=(day,month)=>typeof day==="string"&&day.startsWith(month+"-")&&/^\d{4}-\d{2}-\d{2}$/.test(day)&&!Number.isNaN(Date.parse(day))&&new Date(day).toISOString().slice(0,10)===day;
const statuses=new Set(["observed","unavailable","not_attempted","rights_or_evidence_pending"]);
export function validateMarket(d){
  if(d?.schemaVersion!==2||d.status!=="approved"||d.countBasis!=="publication_per_source"||d.countryBasis!=="publisher_origin_where_verified"||!["gal_index_date","publication_month"].includes(d.dateBasis)||d.coverageBasis!=="observed_index_not_editorial_census"||!["months","sources","themes","rows","references"].every(k=>Array.isArray(d[k]))||!d.months.length||!d.sources.length||!d.themes.length)return false;
  const {months,sources,themes}=d;
  if(!unique(months)||months.some(m=>!validMonth(m))||months.join()!==[...months].sort().join()||!unique(sources.map(s=>s.id))||!unique(themes.map(t=>t.id))||sources.some(s=>!s.id||!s.name||!(s.countryStatus==="verified"&&/^[A-Z]{2}$/.test(s.country)||s.countryStatus==="provisional"&&s.country===""))||themes.some(t=>!t.id||!t.name))return false;
  const ids=new Set(sources.map(s=>s.id)),topics=new Set(themes.map(t=>t.id)),keys=new Map();
  for(const row of d.rows){
    const k=JSON.stringify([row.month,row.source]),observed=row.coverage==="observed";
    if(keys.has(k)||!months.includes(row.month)||!ids.has(row.source)||!statuses.has(row.coverage)||!Array.isArray(row.observedDays)||!unique(row.observedDays)||row.observedDays.some(day=>!validDay(day,row.month))||!row.themes||Object.keys(row.themes).length!==themes.length||Object.keys(row.themes).some(id=>!topics.has(id)))return false;
    if(observed?(!row.observedDays.length||!integer(row.total)||!integer(row.unclassified)||row.unclassified>row.total||Object.values(row.themes).some(n=>!integer(n)||n>row.total-row.unclassified)):(row.observedDays.length||row.total!==null||row.unclassified!==null||Object.values(row.themes).some(n=>n!==null)))return false;
    keys.set(k,row);
  }
  if(keys.size!==months.length*sources.length||!d.rows.some(r=>r.coverage==="observed"))return false;
  return unique(d.references.map(r=>r.id))&&d.references.every(r=>r.id&&keys.get(JSON.stringify([r.month,r.source]))?.coverage==="observed"&&typeof r.title==="string"&&r.title&&Array.isArray(r.themes)&&unique(r.themes)&&r.themes.every(t=>topics.has(t))&&typeof r.url==="string"&&/^https?:\/\//.test(r.url));
}
export function marketMetrics(d,{country="",source="",theme="",start,end}){
  if(!validateMarket(d)||theme&&!d.themes.some(t=>t.id===theme))return null;
  const sources=d.sources.filter(s=>(!country||s.country===country)&&(!source||s.id===source));
  const ids=new Set(sources.map(s=>s.id)),months=d.months.filter(m=>m>=start&&m<=end);
  const rows=d.rows.filter(r=>ids.has(r.source)&&months.includes(r.month));
  const observed=rows.filter(r=>r.coverage==="observed");
  const amount=r=>theme?r.themes[theme]:r.total;
  const sum=(a,f)=>{const values=a.map(f).filter(n=>n!==null);return values.length?values.reduce((n,v)=>n+v,0):null};
  const rank=a=>a.sort((x,y)=>(y.count??-1)-(x.count??-1)||x.name.localeCompare(y.name,"pt-BR"));
  const bySource=rank(sources.map(s=>({...s,count:sum(rows.filter(r=>r.source===s.id),amount)})));
  const byCountry=rank([...new Set(sources.map(s=>s.country))].map(id=>({id,name:countryName(id),count:sum(bySource.filter(s=>s.country===id),s=>s.count)})));
  const byTheme=rank(d.themes.filter(t=>!theme||t.id===theme).map(t=>({...t,count:sum(rows,r=>r.themes[t.id])})));
  const expectedDays=rows.reduce((n,r)=>{const [y,m]=r.month.split("-").map(Number);return n+new Date(Date.UTC(y,m,0)).getUTCDate()},0);
  return {total:sum(rows,amount),bySource,byCountry,byTheme,monthly:months.map(month=>({month,count:sum(rows.filter(r=>r.month===month),amount)})),coverage:{observedSourceMonths:observed.length,expectedSourceMonths:rows.length,observedSourceDays:observed.reduce((n,r)=>n+r.observedDays.length,0),expectedSourceDays:expectedDays},references:d.references.filter(r=>ids.has(r.source)&&months.includes(r.month)&&(!theme||r.themes.includes(theme)))};
}
