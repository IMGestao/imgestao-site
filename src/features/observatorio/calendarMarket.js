import {isPublicLink} from "./marketRegionNews.js";

export const calendarRoot="/observatorio/market/calendar-2026/";
export const calendarRegions=["NA","CA","SA","EU","AF","AS","OC","AN","XX"];
const methodNames=new Set(["context","reviewed","structured","event_location","primary_subject","context_refined","ambiguous","insufficient"]);
const integer=value=>Number.isSafeInteger(value)&&value>=0;

export function validateCalendar(data){
  if(data?.schema!==1||data.total!==921100||data.basis!=="subject"||
    data.months?.length!==12||data.agencies?.length!==6||
    JSON.stringify(data.regionCodes)!==JSON.stringify(calendarRegions)||
    !Array.isArray(data.cells)||!data.files)return false;
  if(data.months.some((month,index)=>month!=="2026-"+String(index+1).padStart(2,"0"))||
    new Set(data.agencies.map(a=>a.id)).size!==6)return false;
  const totals={},seen=new Set();
  let total=0;
  for(const cell of data.cells){
    if(!Array.isArray(cell)||cell.length!==4)return false;
    const [month,mask,region,count]=cell,key=[month,mask,region].join(":");
    if(!integer(month)||month>11||!integer(mask)||mask<1||mask>63||
      !calendarRegions.includes(region)||!integer(count)||count===0||seen.has(key))return false;
    seen.add(key);total+=count;
    const group=month+":"+region;totals[group]=(totals[group]||0)+count;
  }
  if(total!==data.total)return false;
  for(const [key,entry] of Object.entries(data.files)){
    if(!integer(entry.count)||entry.count!==totals[key]||!Array.isArray(entry.chunks))return false;
    const [month,region]=key.split(":");
    let sum=0;
    for(const chunk of entry.chunks){
      if(!new RegExp("^"+data.months[+month]+"-"+region.toLowerCase()+"-[0-9]{3}\\.json\\.gz$").test(chunk.file)||
        !/^[a-f0-9]{64}$/.test(chunk.sha256)||!integer(chunk.count)||chunk.count<1||chunk.count>5000)return false;
      sum+=chunk.count;
    }
    if(sum!==entry.count)return false;
  }
  return Object.keys(totals).every(key=>data.files[key])&&
    Object.values(data.evidence).every(integer)&&Object.values(data.evidence).reduce((a,b)=>a+b,0)===total;
}

export function calendarCounts(data,month="all",agency="all"){
  const counts=Object.fromEntries(calendarRegions.map(region=>[region,0]));
  const index=data.agencies.findIndex(a=>a.id===agency);
  for(const [m,mask,region,n] of data.cells){
    if((month!=="all"&&m!==+month)||(agency!=="all"&&(index<0||!(mask&(1<<index)))))continue;
    counts[region]+=n;
  }
  return counts;
}

export async function loadCalendarRows(data,month,region,signal){
  const entry=data.files[month+":"+region];
  if(!entry)return [];
  const all=[];
  for(const chunk of entry.chunks){
    const response=await fetch(calendarRoot+chunk.file,{signal});
    if(!response.ok)throw Error("Arquivo indisponível");
    const bytes=await response.arrayBuffer();
    const hash=[...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(n=>n.toString(16).padStart(2,"0")).join("");
    if(hash!==chunk.sha256)throw Error("Arquivo de outra edição");
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    const rows=JSON.parse(await new Response(stream).text());
    if(!Array.isArray(rows)||rows.length!==chunk.count)throw Error("Contagem divergente");
    for(const row of rows){
      if(!Array.isArray(row)||row.length!==7||(row[0]!==null&&!isPublicLink(row[0]))||
        (row[1]!==null&&(typeof row[1]!=="string"||row[1].length>300))||
        !integer(row[2])||row[2]<1||row[2]>63||!Array.isArray(row[3])||
        !Array.isArray(row[5])||![...row[3],...row[5]].every(c=>/^[A-Z]{2}$/.test(c))||
        !methodNames.has(row[4])||typeof row[6]!=="string"||
        !row[6].startsWith(data.months[+month]+"-"))throw Error("Metadado inválido");
      all.push(row);
    }
  }
  if(all.length!==entry.count)throw Error("Lista incompleta");
  return all;
}
