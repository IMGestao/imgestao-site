// Monthly rows: YYYY-MM, channel (0 direct / 1 credited), URLs, matched URLs,
// three distinct axis counts and nineteen counts in TOP-001 ... TOP-019 order.
export function readEdition(data,topics){
  if(data.version!==1||data.rows.length!==24||topics.length!==19||
     topics.some((t,i)=>t.id!=="TOP-"+String(i+1).padStart(3,"0")||t.axis!==(i<6?0:i<12?1:2)))throw Error("AFP: taxonomia ou edição inválida");
  const months=Array.from({length:12},(_,i)=>i===0?"2025-12":"2026-"+String(i).padStart(2,"0"));
  const rows=data.rows.map(([month,channel,urls,matches,...values],i)=>{
    const axes=values.slice(0,3),counts=values.slice(3);
    if(month!==months[i%12]||channel!==Math.floor(i/12)||values.length!==22||
       ![urls,matches,...values].every(n=>Number.isSafeInteger(n)&&n>=0)||matches>urls||
       axes.some(n=>n>matches)||axes.reduce((a,b)=>a+b,0)<matches||
       axes.some((n,k)=>n>counts.reduce((s,v,j)=>s+(topics[j].axis===k?v:0),0))||
       counts.some((n,j)=>n>axes[topics[j].axis]))throw Error("AFP: série inconsistente");
    return {month,channel,urls,matches,axes,counts};
  });
  return {months,rows};
}

export function seriesFor(edition,start,end,channel="all"){
  return edition.months.slice(start,end+1).map(month=>{
    const rows=edition.rows.filter(r=>r.month===month&&(channel==="all"||r.channel===Number(channel)));
    const sum=fn=>rows.reduce((s,r)=>s+fn(r),0);
    return {month,urls:sum(r=>r.urls),matches:sum(r=>r.matches),
      axes:rows[0].axes.map((_,i)=>sum(r=>r.axes[i])),
      counts:rows[0].counts.map((_,i)=>sum(r=>r.counts[i]))};
  });
}
