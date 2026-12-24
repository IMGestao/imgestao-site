import {isPublicLink} from "./marketRegionNews.js";

export const calendarRoot="/observatorio/market/calendar-2026/";
export const calendarRegions=["NA","CA","SA","EU","AF","AS","OC","AN","XX"];
const methodNames=new Set(["context","reviewed","structured","event_location","primary_subject","context_refined","ambiguous","insufficient","global","multilingual_event","multilingual_primary","multilingual_context"]);
const integer=value=>Number.isSafeInteger(value)&&value>=0;

export function validateCalendar(data){
  if(data?.schema!==1||(data.baselineTotal??921100)!==921100||!integer(data.pilotTotal??0)||!integer(data.total)||data.total!==(data.baselineTotal??921100)+(data.pilotTotal??0)||data.basis!=="subject"||
    data.months?.length!==12||!Array.isArray(data.agencies)||data.agencies.length<6||data.agencies.length>30||
    JSON.stringify(data.regionCodes)!==JSON.stringify(calendarRegions)||
    !Array.isArray(data.cells)||!data.files)return false;
  if(data.months.some((month,index)=>month!=="2026-"+String(index+1).padStart(2,"0"))||
    new Set(data.agencies.map(a=>a.id)).size!==data.agencies.length)return false;
  const totals={},seen=new Set();
  let total=0;
  for(const cell of data.cells){
    if(!Array.isArray(cell)||cell.length!==4)return false;
    const [month,mask,region,count]=cell,key=[month,mask,region].join(":");
    if(!integer(month)||month>11||!integer(mask)||mask<1||mask>2**data.agencies.length-1||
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
    if((Array.isArray(month)?m<month[0]||m>month[1]:month!=="all"&&m!==+month)||(agency!=="all"&&(index<0||!(mask&(1<<index)))))continue;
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
      if(!Array.isArray(row)||(![7,8,9].includes(row.length))||(row[0]!==null&&!isPublicLink(row[0]))||
        (row[1]!==null&&(typeof row[1]!=="string"||row[1].length>300))||
        !integer(row[2])||row[2]<1||row[2]>2**data.agencies.length-1||!Array.isArray(row[3])||
        !Array.isArray(row[5])||![...row[3],...row[5]].every(c=>/^[A-Z]{2}$/.test(c))||
        !methodNames.has(row[4])||typeof row[6]!=="string"||
        !row[6].startsWith(data.months[+month]+"-")||
        (row.length>=8&&!["publication","collection_observation","index_observation"].includes(row[7]))||
        (row.length===9&&row[8]!=="ai_candidate"))throw Error("Metadado inválido");
      all.push(row);
    }
  }
  if(all.length!==entry.count)throw Error("Lista incompleta");
  return all.sort((a,b)=>b[6].localeCompare(a[6])||(b[0]||"").localeCompare(a[0]||""));
}

export function calendarAgencyLabel(agency){
  const name=agency.id==="dpa"?"dpa (Deutsche Presse-Agentur)":agency.name;
  if(agency.coverage!=="pilot")return name;
  if(agency.enabled)return name+" · piloto";
  return name+(agency.validationStatus==="review"?" · em revisão":" · sem amostras validadas");
}

export function calendarDateLabel(value){
  return new Intl.DateTimeFormat("pt-BR",{day:"numeric",month:"long",year:"numeric",timeZone:"UTC"}).format(new Date(value+"T12:00:00Z"));
}

 
// A credit identifies an agency. Only its verified direct host identifies the
// editorial origin here; a republication may have a different country.
export function calendarEditorialCountry(data,row){
  if(!row[0])return null;
  const host=new URL(row[0]).hostname.toLowerCase().replace(/\.$/,"");
  const origins=new Set(data.agencies.filter((a,i)=>(row[2]&(1<<i))&&a.originCountry&&
    a.directDomains?.some(d=>host===d||host.endsWith("."+d))).map(a=>a.originCountry));
  return origins.size===1?[...origins][0]:null;
}
