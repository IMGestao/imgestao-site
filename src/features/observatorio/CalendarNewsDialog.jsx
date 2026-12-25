import {useEffect,useMemo,useRef,useState} from "react";
import IsolatedContinent from "./IsolatedContinent";
import {calendarCounts,loadCalendarRows,calendarEditorialCountry} from "./calendarMarket";
import {formatMonth} from "./periodFormat";
import {SingleMonthFilter} from "./PeriodFilter";

const fmt=value=>value.toLocaleString("pt-BR");
const normalize=value=>(value||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLocaleLowerCase("pt-BR");
const countryNames=new Intl.DisplayNames(["pt-BR"],{type:"region"});
const methodLabels={reviewed:"Local confirmado na matéria",structured:"Local indicado em metadados",
  context:"Local estimado pelo título",event_location:"Local principal do fato",
  primary_subject:"País do primeiro sujeito",context_refined:"Local estimado pelo contexto",
  ambiguous:"Região principal indeterminada",insufficient:"Localização não determinada",
  global:"Alcance global · sem país principal",multilingual_event:"Local do fato (título multilíngue)",
  multilingual_primary:"País do primeiro sujeito (título multilíngue)",multilingual_context:"Local inferido de título multilíngue"};
const host=url=>url?new URL(url).hostname.replace(/^www\./,""):"Link indisponível";

export default function CalendarNewsDialog({code,name,color,data,start,end,agency,onDismiss}){
  const dialog=useRef(null),scroll=useRef(null);
  const [month,setMonth]=useState(()=>{
    for(let index=end;index>=start;index--){if(calendarCounts(data,String(index),agency)[code]>0)return String(index)}
    return String(end);
  });
  const [result,setResult]=useState({status:"loading",rows:[]});
  const [attempt,setAttempt]=useState(0),[query,setQuery]=useState(""),[page,setPage]=useState(0),[scope,setScope]=useState("all");
  useEffect(()=>{
    const node=dialog.current;node.showModal();
    return ()=>{if(node.open)node.close()};
  },[]);
  useEffect(()=>{
    const controller=new AbortController();
    loadCalendarRows(data,month,code,controller.signal)
      .then(rows=>{if(!controller.signal.aborted)setResult({status:"ready",rows});})
      .catch(()=>{if(!controller.signal.aborted)setResult({status:"error",rows:[]});});
    return ()=>controller.abort();
  },[data,month,code,attempt]);
  const agencyIndex=data.agencies.findIndex(a=>a.id===agency);
  const scoped=useMemo(()=>result.rows.filter(row=>agency==="all"||!!(row[2]&(1<<agencyIndex))),[result.rows,agency,agencyIndex]);
  const expected=calendarCounts(data,month,agency)[code];
  const rangeTotal=calendarCounts(data,[start,end],agency)[code];
  const valid=result.status==="ready"&&scoped.length===expected;
  const search=normalize(query.trim());
  const matches=useMemo(()=>scoped.filter(row=>{
    if(scope==="global"&&row[4]!=="global"||scope==="undetermined"&&row[4]==="global")return false;
    const editorial=calendarEditorialCountry(data,row);
    return !search||normalize([row[1],host(row[0]),methodLabels[row[4]],editorial?countryNames.of(editorial):"",
      row[8]==="ai_candidate"?"Inteligência artificial Ciência e tecnologia":"",
      ...row[3].map(c=>countryNames.of(c)),...row[5].map(c=>countryNames.of(c))].join(" ")).includes(search);
  }),[scoped,search,data,scope]);
  const pages=Math.max(1,Math.ceil(matches.length/50)),current=Math.min(page,pages-1);
  const visible=matches.slice(current*50,(current+1)*50);
  const move=next=>{setPage(next);scroll.current?.scrollTo({top:0})};
  return <dialog ref={dialog} className="region-news-dialog" style={{"--region-color":color}}
    aria-labelledby="region-dialog-title" onCancel={event=>{event.preventDefault();onDismiss()}}
    onClick={event=>{if(event.target===event.currentTarget)onDismiss()}}>
    <div className="region-dialog-shell">
      <header className="region-dialog-header">
        <div><span className="region-eyebrow">Notícias de mercado · 2026</span><h2 id="region-dialog-title">{name}</h2><p>Foco geográfico da notícia</p></div>
        <button type="button" className="region-close" onClick={onDismiss} aria-label="Fechar notícias da região" autoFocus>×</button>
      </header>
      <div className="region-dialog-body">
        <aside className="region-focus">
          <div className="region-isolated"><IsolatedContinent code={code} name={name} subject/></div>
          <div className="region-quantity"><strong>{fmt(expected)}</strong><span>notícias no mês selecionado</span></div>
          {start!==end&&<p className="region-method">{fmt(rangeTotal)} notícias no período consultado ({formatMonth(data.months[start])} a {formatMonth(data.months[end])}).</p>}
          <p className="region-method">Localização estimada pelos títulos disponíveis.</p>
        </aside>
        <section className="region-news-pane" aria-labelledby="region-list-title">
          <h3 id="region-list-title">Notícias da região</h3>
          <div className="region-controls">
            <SingleMonthFilter months={data.months} selected={+month} min={start} max={end} onChange={index=>{if(String(index)===month)return;setMonth(String(index));setResult({status:"loading",rows:[]});setQuery("");setScope("all");move(0)}}/>
            {code==="XX"&&data.recalibration&&<label>Alcance geográfico<select value={scope} onChange={event=>{setScope(event.target.value);move(0)}}><option value="all">Todos</option><option value="global">Alcance global</option><option value="undetermined">Não determinada</option></select></label>}
            <label>Buscar neste mês<input type="search" placeholder="Título, veículo ou país" value={query} onChange={event=>{setQuery(event.target.value);move(0)}}/></label>
          </div>
          {result.status==="loading"?<p role="status">Carregando notícias…</p>:
            !valid?<div role="alert"><p>Não foi possível conferir a lista deste mês.</p><button type="button" onClick={()=>{setResult({status:"loading",rows:[]});setAttempt(n=>n+1)}}>Tentar novamente</button></div>:
            <>
              <p role="status" className="region-results">{fmt(matches.length)} notícias encontradas · {formatMonth(data.months[+month])}</p>
              <div className="region-list-scroll" ref={scroll} tabIndex={0} aria-label="Lista de notícias com rolagem">
                <ul className="region-news-list">{visible.map((row,index)=><li key={current*50+index}>
                  <article className="region-news-item">
                    {row[0]?<a className="region-news-link" href={row[0]} target="_blank" rel="noopener noreferrer">{row[1]||"Abrir notícia · "+host(row[0])}</a>:<span>Referência sem link disponível</span>}
                    <p>{host(row[0])} · {row[7]==="publication"?"Publicada em ":"Observada em "}{row[6].split("-").reverse().join("/")}</p>
                    <p>{data.agencies.filter((_,i)=>row[2]&(1<<i)).map(a=>a.name).join(" · ")}</p>
                    {calendarEditorialCountry(data,row)&&<p>Origem editorial verificada · {countryNames.of(calendarEditorialCountry(data,row))}</p>}
                    {row[8]==="ai_candidate"&&<p>Classificação candidata · Ciência e tecnologia · Inteligência artificial (TOP-013)</p>}
                    <p>{methodLabels[row[4]]}{row[3].length?" · "+row[3].map(c=>countryNames.of(c)).join(", "):""}</p>
                    {row[5].length>0&&<p>Outros países citados · {row[5].map(c=>countryNames.of(c)).join(", ")}</p>}
                  </article>
                </li>)}</ul>
                {matches.length===0&&<p>Nenhuma notícia corresponde à busca neste mês.</p>}
              </div>
              <nav className="history-pages" aria-label="Paginação das notícias">
                <button type="button" disabled={current===0} onClick={()=>move(current-1)}>Anterior</button>
                <span>Página {fmt(current+1)} de {fmt(pages)}</span>
                <button type="button" disabled={current+1===pages} onClick={()=>move(current+1)}>Próxima</button>
              </nav>
            </>}
        </section>
      </div>
    </div>
  </dialog>;
}
