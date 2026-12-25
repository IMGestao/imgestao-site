import {useEffect,useRef,useState} from "react";
import {createPortal} from "react-dom";

import {formatMonth,monthNames as names} from "./periodFormat";
const longNames=["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"];


function CalendarIcon(){
  return <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18m-13 5h2m4 0h2"/></svg>;
}

function MonthPicker({months,initial,min,max,id,onConfirm,onClose}){
  const [draft,setDraft]=useState(initial);
  const years=[...new Set(months.slice(min,max+1).map(m=>m.slice(0,4)))];
  const [year,setYear]=useState(months[initial].slice(0,4));
  const panel=useRef(null);
  useEffect(()=>{
    const selected=panel.current?.querySelector('[aria-pressed="true"]:not(:disabled)');
    (selected||panel.current?.querySelector('button:not(:disabled)'))?.focus();
  },[]);
  const yearIndex=years.indexOf(year);
  return <div className="beta04-month-panel" id={id} ref={panel} role="group" aria-label="Selecionar mês e ano" onKeyDown={e=>{if(e.key==="Escape"){e.preventDefault();e.stopPropagation();onClose()}}}>
    <div className="beta04-month-heading">
      <button type="button" aria-label="Ano anterior" disabled={yearIndex<=0} onClick={()=>setYear(years[yearIndex-1])}><span aria-hidden="true">‹</span></button>
      <strong aria-live="polite" data-picker-year={year}>{year}</strong>
      <button type="button" aria-label="Próximo ano" disabled={yearIndex>=years.length-1} onClick={()=>setYear(years[yearIndex+1])}><span aria-hidden="true">›</span></button>
    </div>
    <div className="beta04-month-grid">
      {names.map((name,i)=>{
        const key=year+"-"+String(i+1).padStart(2,"0");
        const index=months.indexOf(key);
        const allowed=index>=min&&index<=max;
        return <button key={key} type="button" data-period-month={key} aria-label={longNames[i]+" de "+year} aria-pressed={index>=0&&index===draft} disabled={!allowed} onClick={()=>setDraft(index)}>{name}</button>;
      })}
    </div>
    <p className="beta04-month-hint">Meses sem dados ou fora do intervalo estão desabilitados.</p>
    <div className="beta04-month-actions">
      <button type="button" onClick={onClose}>Cancelar</button>
      <button type="button" className="beta04-month-confirm" onClick={()=>onConfirm(draft)}>Confirmar</button>
    </div>
  </div>;
}

export default function PeriodFilter({months,start,end,onStart,onEnd,compact=false,showPresets=true}){
  const [open,setOpen]=useState("");
  const startRef=useRef(null),endRef=useRef(null);
  const [popupPosition,setPopupPosition]=useState(null);
  useEffect(()=>{
    if(!open)return;
    const reposition=()=>{
      const rect=(open==="start"?startRef:endRef).current?.getBoundingClientRect();
      if(!rect)return;
      const width=Math.min(340,window.innerWidth-24);
      const height=Math.min(390,window.innerHeight-24);
      const left=Math.max(12,Math.min(rect.left,window.innerWidth-width-12));
      const below=window.innerHeight-rect.bottom;
      const preferred=below>=height||below>=rect.top?rect.bottom+6:rect.top-height-6;
      const top=Math.max(12,Math.min(preferred,window.innerHeight-height-12));
      setPopupPosition({position:"fixed",top,left,width,maxHeight:window.innerHeight-top-12,overflowY:"auto",zIndex:9999});
    };
    reposition();
    window.addEventListener("resize",reposition);
    window.addEventListener("scroll",reposition,true);
    return ()=>{window.removeEventListener("resize",reposition);window.removeEventListener("scroll",reposition,true)};
  },[open]);
  const last=months.length-1;
  function close(){
    setOpen("");
    (open==="start"?startRef:endRef).current?.focus();
  }
  function apply(index){
    if(open==="start"&&index<=end)onStart(index);
    if(open==="end"&&index>=start)onEnd(index);
    close();
  }
  function preset(n){
    setOpen("");
    onStart(n===0?0:Math.max(0,months.length-n));
    onEnd(last);
  }
  return <fieldset className={"beta04-period"+(compact?" beta04-period-compact":"")}>
    <legend>Período de análise</legend>
    <div className="beta04-period-fields">
      <div>
        <span className="beta04-period-label" id="obs-period-start-label">De</span>
        <button type="button" id="obs-period-start" className="beta04-period-trigger" ref={startRef} aria-labelledby="obs-period-start-label obs-period-start-value" aria-expanded={open==="start"} aria-controls="obs-period-month-panel" data-value={months[start]} onClick={()=>setOpen(open==="start"?"":"start")}><CalendarIcon/><span id="obs-period-start-value">{formatMonth(months[start])}</span></button>
      </div>
      <div>
        <span className="beta04-period-label" id="obs-period-end-label">Até</span>
        <button type="button" id="obs-period-end" className="beta04-period-trigger" ref={endRef} aria-labelledby="obs-period-end-label obs-period-end-value" aria-expanded={open==="end"} aria-controls="obs-period-month-panel" data-value={months[end]} onClick={()=>setOpen(open==="end"?"":"end")}><CalendarIcon/><span id="obs-period-end-value">{formatMonth(months[end])}</span></button>
      </div>
    </div>
    {open&&popupPosition&&createPortal(<div className="beta04-period beta04-period-popover" style={popupPosition}><MonthPicker key={open} months={months} id="obs-period-month-panel" initial={open==="start"?start:end} min={open==="start"?0:start} max={open==="start"?end:last} onConfirm={apply} onClose={close}/></div>,document.body)}
    {!compact&&showPresets&&<div className="beta04-period-presets" aria-label="Seleção rápida"><span>Últimos meses</span><div>{[3,6,12,0].map(n=>{const active=end===last&&start===(n===0?0:Math.max(0,months.length-n))&&(n===0||n<months.length);return <button type="button" key={n} data-period-preset={n} disabled={n>months.length} aria-pressed={active} onClick={()=>preset(n)}>{n===0?"Todo o período":n+" meses"}</button>})}</div></div>}
  </fieldset>;
}

/* Same calendar in an existing native dialog; keep it in the dialog's top layer. */
export function SingleMonthFilter({months,selected,min=0,max=months.length-1,onChange}){
  const [open,setOpen]=useState(false);
  const trigger=useRef(null);
  const close=()=>{setOpen(false);trigger.current?.focus()};
  return <div className="beta04-period region-month-filter">
    <span className="beta04-period-label" id="region-month-label">Mês da lista</span>
    <button type="button" ref={trigger} id="region-month" className="beta04-period-trigger" aria-labelledby="region-month-label region-month-value" aria-expanded={open} aria-controls={open?"region-month-panel":undefined} data-value={months[selected]} onClick={()=>setOpen(value=>!value)}><CalendarIcon/><span id="region-month-value">{formatMonth(months[selected])}</span></button>
    {open&&<div className="region-month-overlay"><MonthPicker months={months} id="region-month-panel" initial={selected} min={min} max={max} onClose={close} onConfirm={index=>{onChange(index);close()}}/></div>}
  </div>;
}
