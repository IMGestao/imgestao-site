// Public preview link metadata is bound to the exact weekly aggregate. Every cell
// must reconcile, including records whose URL cannot safely be displayed.
import {regionCodes} from "./marketWeeklyMetrics.js";

export function isPublicLink(value){
  if(typeof value!=="string"||value.length>4096||/[\s\\]/.test(value)||
    [...value].some(c=>c.charCodeAt(0)<32||c.charCodeAt(0)===127))return false;
  try{
    const u=new URL(value);
    return ["http:","https:"].includes(u.protocol)&&!u.username&&!u.password&&
      (!u.port||["80","443"].includes(u.port))&&!u.hash&&
      /\.[a-z][a-z0-9-]*$/i.test(u.hostname)&&
      !/\.(local|localhost|internal|test|invalid|example|onion|lan|home|corp|private|intranet|arpa)$/i.test(u.hostname)&&
      !/^(localhost|intranet|internal|private)\./i.test(u.hostname);
  }catch{return false}
}

export function unpackRegion(data,code,cube,geo){
  const index=regionCodes.indexOf(code),subject=geo.basis==="subject";
  if(index<0||data?.schema!==(subject?2:1)||data.region!==code||data.cubeSha256!==cube.sourceSha256||
    data.regionsSha256!==(subject?geo.regionsSha256:"533f2eb1e83a6b318728f462e790e0dce6ef228cd3b2e3711ab900d432f5fae9")||
    (subject?data.basis!=="subject":data.basis==="subject")||
    !Array.isArray(data.records))throw Error("Edição geográfica incompatível.");
  const counts=Array(cube.cells.length).fill(0),seen=new Set();
  for(const row of data.records){
    if(!Array.isArray(row)||row.length!==(subject?6:3))throw Error("Registro inválido.");
    const [cell,url,title,countries,method,secondary]=row;
    if(subject&&(!Array.isArray(countries)||new Set(countries).size!==countries.length||!countries.every(c=>typeof c==="string"&&/^[A-Z]{2}$/.test(c))||
      (code==="XX"?countries.length!==0||!["ambiguous","insufficient"].includes(method):countries.length===0||!["reviewed","structured","context","event_location","primary_subject","context_refined"].includes(method))))throw Error("Evidência geográfica inválida.");
    if(subject&&(!Array.isArray(secondary)||new Set(secondary).size!==secondary.length||
      !secondary.every(c=>typeof c==="string"&&/^[A-Z]{2}$/.test(c)&&!countries.includes(c))||
      (["primary_subject","event_location"].includes(method)&&countries.length!==1)))throw Error("País principal ou referências secundárias inválidas.");
    if(!Number.isInteger(cell)||cell<0||cell>=counts.length||
      (url!==null&&(!isPublicLink(url)||seen.has(url)))||
      (title!==null&&(url===null||typeof title!=="string"||!title.trim()||title.length>300)))throw Error("Metadado inválido.");
    if(url)seen.add(url);
    counts[cell]++;
  }
  if(counts.some((n,i)=>n!==geo.rows[i][index]))throw Error("A lista não confere com o mapa.");
  return data.records;
}

export function selectRegionNews(records,cube,edition,filters){
  return records.flatMap(([index,url,title,countries=[],method=null,secondary=[]],ordinal)=>{
    const [day,agencies,category,status]=cube.cells[index];
    const date=edition.daily[day-1].date;
    if((filters.agency!=="all"&&!agencies.includes(filters.agency))||
       (filters.category!=="all"&&filters.category!==category)||
       (filters.day!=="all"&&filters.day!==date)||
       (filters.status!=="all"&&filters.status!==status))return [];
    return [{ordinal,url,title,date,agencies,category,status,countries,method,secondary}];
  });
}
